"""固定布线脚本 · 第一段：直连。单位 mil。

规则（2026-12-06 与用户确定）：
  R0 电源侧优先：电源主干（来源连接器 → 输入电容 → 稳压器 → 输出电容）最先布；稳压器同网络的两脚按焊盘宽度相连
     （≤ 40 mil），不成为电流瓶颈；其次其余电源连接，最后信号。
  R1 电气上相关、排布时靠在一起的器件（去耦电容—芯片电源脚、限流电阻—LED、上拉 / 下拉电阻—芯片引脚、
     滤波电容—稳压器）优先由本脚本直连，不交给布线引擎。
  R2 两焊盘中心在同一水平线或竖直线上：走一条直线。
     两焊盘近似对齐（一方中心的水平 / 竖直线穿过另一方焊盘铜皮）也算直线，线在另一焊盘铜皮内结束。
  R3 不能横平竖直直连时走 45° 夹角，候选形状：45° 斜线、直—斜、斜—直、直—斜—直、倒角 L（横—45°—竖 / 竖—45°—横）。
     斜段长于 DIAG_LIMIT 的形状不用（用户要求「直线加拐角」，避免整段长斜线；偏差大时自然选倒角 L），
     其余选拐角最少的，再选最短的，最后按上面的顺序。
  R4 每段都做间距检查：与其他网络的焊盘、地过孔及其短线、已布的其他网络走线 ≥ CLEAR（另加线宽一半），
     离板边 ≥ EDGE；不通过换下一种形状，全部不通过的连接留给布线引擎。
  R5 主地网络不布线（整板铺铜 + 过孔，见 ground.py）。线宽按网络线宽；短连接（≤ NECK_LEN）进入比线宽窄的焊盘时，
     整段收窄到焊盘宽度，但不低于信号线下限。
  R6 只直连短连接：直线 ≤ MAX_STRAIGHT，夹角 ≤ MAX_ANGLED。先布全部直线，再布夹角，各自按长度从短到长；
     每个网络的连接取最小生成树，横竖对齐的焊盘对权重 × ALIGN_BONUS，使生成树优先选能走直线的连接。
直连之后，剩余连接交给编辑器布线引擎（保留已有走线），按所选风格完成。
同样的焊盘坐标得到同样的走线，与调用它的模型无关。
"""
from __future__ import annotations

import math

MM = 1 / 0.0254
CLEAR = 8.0                 # 走线与其他网络铜皮的间距
EDGE = 0.3 * MM             # 离板边
TOL = 0.5                   # 视为对齐的坐标差
MAX_STRAIGHT = 20 * MM
MAX_ANGLED = 8 * MM
NECK_LEN = 5 * MM
CHAMFER = 20.0              # 倒角 L 的 45° 段在每个轴上的长度上限
DIAG_LIMIT = 1.0 * MM       # 斜段超过 1 mm 视为「长斜线」，不用
ALIGN_BONUS = 0.7
TRUNK_SAME_REF_MAX = 40.0    # 稳压器同网络两脚相连的线宽上限（约 1 A）
SAME_REF_MAX = 3 * MM       # 同一器件两引脚之间只直连 3 mm 以内的（芯片角上的相邻电源脚）
SIGNAL_FLOOR = 8.0
VIA_DIA = 0.6 * MM
TRACK_GROUND = 0.3 * MM


# ---------------------------------------------------------------- 几何 ----

def _pt_seg(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d) -> float:
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def seg_rect(a, b, r) -> float:
    x0, y0, x1, y1 = r
    if any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in (a, b)):
        return 0.0
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))


def pad_box(p: dict) -> tuple[float, float, float, float]:
    w, h = (p["w"], p["h"]) if round((p.get("rot") or 0) / 90) % 2 == 0 else (p["h"], p["w"])
    return p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2


def _sign(v: float) -> int:
    return 1 if v > 0 else -1


def shapes(a: tuple, b: tuple, box_a: tuple | None = None, box_b: tuple | None = None, width: float = 0) -> list[tuple[str, list[tuple]]]:
    """从 a 到 b 的候选形状（只含横、竖、45° 段），按 R2 / R3 的顺序。
    给出焊盘外框时，两焊盘近似对齐（一方中心的水平 / 竖直线穿过另一方焊盘铜皮）也算直线：线从该焊盘中心出发，
    在另一焊盘的铜皮内结束，避免为几 mil 的偏差走一个小折线。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    adx, ady = abs(dx), abs(dy)
    if adx <= TOL or ady <= TOL:
        return [("直线", [a, b])]
    sx, sy = _sign(dx), _sign(dy)
    out = []
    if box_a and box_b:
        hw = width / 2
        if adx >= ady:  # 横向：a 的水平线穿过 b 的铜皮，或 b 的水平线穿过 a 的铜皮
            if box_b[1] + hw <= a[1] <= box_b[3] - hw:
                out.append(("直线", [a, (b[0], a[1])]))
            if box_a[1] + hw <= b[1] <= box_a[3] - hw:
                out.append(("直线", [(a[0], b[1]), b]))
        else:
            if box_b[0] + hw <= a[0] <= box_b[2] - hw:
                out.append(("直线", [a, (a[0], b[1])]))
            if box_a[0] + hw <= b[0] <= box_a[2] - hw:
                out.append(("直线", [(b[0], a[1]), b]))
    if abs(adx - ady) <= TOL:
        out.append(("45° 斜线", [a, b]))
    else:
        if adx > ady:  # 主轴为横
            s = adx - ady
            out += [("直—斜", [a, (a[0] + sx * s, a[1]), b]),
                    ("斜—直", [a, (a[0] + sx * ady, b[1]), b]),
                    ("直—斜—直", [a, (a[0] + sx * s / 2, a[1]), (b[0] - sx * s / 2, b[1]), b])]
        else:
            s = ady - adx
            out += [("直—斜", [a, (a[0], a[1] + sy * s), b]),
                    ("斜—直", [a, (b[0], a[1] + sy * adx), b]),
                    ("直—斜—直", [a, (a[0], a[1] + sy * s / 2), (b[0], b[1] - sy * s / 2), b])]
    c = min(CHAMFER, adx, ady)
    out += [("倒角 L", [a, (b[0] - sx * c, a[1]), (b[0], a[1] + sy * c), b]),
            ("倒角 L", [a, (a[0], b[1] - sy * c), (a[0] + sx * c, b[1]), b])]
    clean = []
    for name, pts in out:
        q = [pts[0]] + [p for i, p in enumerate(pts[1:], 1) if math.dist(p, pts[i - 1]) > 1e-6]
        clean.append((name, [(round(x, 3), round(y, 3)) for x, y in q]))
    return clean


def _diag(pts: list) -> float:
    """最长 45° 段的长度。"""
    return max((math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)
                if abs(pts[i][0] - pts[i + 1][0]) > TOL and abs(pts[i][1] - pts[i + 1][1]) > TOL), default=0.0)


def _bends(pts: list) -> int:
    return max(0, len(pts) - 2)


def _length(pts: list) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


# ---------------------------------------------------------------- 规划 ----

class Obstacles:
    def __init__(self, pads: dict, board_mil: tuple[float, float], ground_vias: list[dict], ground_net: str | None,
                 via_dia: float = VIA_DIA, ground_track: float = TRACK_GROUND, existing: list[dict] | None = None,
                 existing_vias: list[dict] | None = None):
        self.w, self.h = board_mil
        self.pads = sorted((pad_box(p), p["net"]) for c in pads.values() for p in c["pads"])  # 排序：结果与读取顺序无关
        self.vias = [((v["x"], v["y"]), via_dia / 2, ground_net) for v in ground_vias]
        self.vias += [((v["x"], v["y"]), (v.get("d") or via_dia) / 2, v["net"]) for v in existing_vias or []]
        self.tracks = [((v["fromX"], v["fromY"]), (v["x"], v["y"]), ground_track / 2, ground_net) for v in ground_vias]
        for t in existing or []:
            self.tracks.append(((t["x0"], t["y0"]), (t["x1"], t["y1"]), t["width"] / 2, t["net"]))

    def clear(self, net: str, pts: list, width: float) -> str | None:
        """返回第一个冲突的描述；无冲突返回 None。"""
        hw = width / 2
        for p in pts:
            if p[0] < EDGE + hw or p[1] < EDGE + hw or p[0] > self.w - EDGE - hw or p[1] > self.h - EDGE - hw:
                return "离板边过近"
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            for box, n in self.pads:
                if n != net and seg_rect(a, b, box) < CLEAR + hw:
                    return f"靠近 {n or '无网络'} 焊盘"
            for c, r, n in self.vias:
                if n != net and _pt_seg(c, a, b) < CLEAR + hw + r:
                    return f"靠近 {n} 过孔"
            for c, d, hw2, n in self.tracks:
                if n != net and seg_seg(a, b, c, d) < CLEAR + hw + hw2:
                    return f"靠近 {n} 走线"
        return None

    def add(self, net: str, pts: list, width: float) -> None:
        for i in range(len(pts) - 1):
            self.tracks.append((pts[i], pts[i + 1], width / 2, net))


def _edges(pads: dict, net: str) -> list[dict]:
    """该网络的最小生成树（Kruskal），横竖对齐的焊盘对权重打折。结果与焊盘读取顺序无关。"""
    pts = sorted(((ref, p) for ref, c in pads.items() for p in c["pads"] if p["net"] == net),
                 key=lambda q: (q[0], q[1]["num"]))
    cands = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            (ra, pa), (rb, pb) = pts[i], pts[j]
            d = math.hypot(pb["x"] - pa["x"], pb["y"] - pa["y"])
            ba, bb = pad_box(pa), pad_box(pb)  # 对齐：中心线穿过对方焊盘铜皮
            aligned = (bb[0] <= pa["x"] <= bb[2] or ba[0] <= pb["x"] <= ba[2] or bb[1] <= pa["y"] <= bb[3] or ba[1] <= pb["y"] <= ba[3])
            cands.append((round(d * (ALIGN_BONUS if aligned else 1), 3), i, j, d))
    parent = list(range(len(pts)))

    def find(k: int) -> int:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    out = []
    for _, i, j, d in sorted(cands):
        fi, fj = find(i), find(j)
        if fi == fj:
            continue
        parent[fi] = fj
        (ra, pa), (rb, pb) = pts[i], pts[j]
        out.append({"net": net, "from": f"{ra}.{pa['num']}", "to": f"{rb}.{pb['num']}", "a": (pa["x"], pa["y"]),
                    "b": (pb["x"], pb["y"]), "length": d, "padMin": min(min(pa["w"], pa["h"]), min(pb["w"], pb["h"])),
                    "boxA": pad_box(pa), "boxB": pad_box(pb),
                    "sameRef": ra == rb})
    return out


def plan_direct(pads: dict, board_mil: tuple[float, float], props: dict[str, dict], ground_net: str | None,
                ground_vias: list[dict] | None = None, via_dia: float = VIA_DIA, ground_track: float = TRACK_GROUND,
                existing: list[dict] | None = None, signal_floor: float = SIGNAL_FLOOR,
                existing_vias: list[dict] | None = None, trunk: set | None = None) -> dict:
    """pads：位号 → {pads: [{num, x, y, w, h, rot, net}]}（绝对坐标）；props：以 PCB 网络名为键的属性
    （netclass.pcb_net_props 的结果，含 widthMil）。
    返回 {tracks, left, stats}。tracks 每条含 net、layer、width、points、shape、from、to。"""
    obs = Obstacles(pads, board_mil, ground_vias or [], ground_net, via_dia, ground_track, existing, existing_vias)
    nets = sorted(n for n in props if n != ground_net)  # 其他地域（如 AGND）按信号布线，见 ground.py
    # 同一器件两引脚：3 mm 以内都可直连（芯片角上相邻的电源脚）；小器件（< 8 焊盘，如 SOT-223 的 VOUT 脚与散热片）
    # 能一条直线连上时也直连；多引脚芯片的引脚之间不从芯片本体下穿过
    small = {r for r, c in pads.items() if len(c["pads"]) < 8}
    edges = [e for n in nets for e in _edges(pads, n)
             if not e["sameRef"] or e["length"] <= SAME_REF_MAX or e["from"].split(".")[0] in small]
    # R0 电源侧优先：电源主干（来源 → 输入电容 → 稳压器 → 输出电容）的连接最先布，其次其余电源连接，最后信号
    trunk = {tuple(t) for t in (trunk or [])}
    for e in edges:
        a_, b_ = tuple(e["from"].split(".", 1)), tuple(e["to"].split(".", 1))
        e["trunk"] = a_ in trunk and b_ in trunk
        e["rank"] = 0 if e["trunk"] else (1 if props.get(e["net"], {}).get("kind") == "power" else 2)
    tracks, left = [], []

    def width_of(e: dict) -> float:
        w = float(props[e["net"]].get("widthMil") or signal_floor)
        if e.get("trunk") and e["sameRef"]:  # 稳压器同网络的两脚（如 AMS1117 的 VOUT 脚与散热片）：按焊盘宽度连，不让它成为瓶颈
            return round(max(w, min(e["padMin"], TRUNK_SAME_REF_MAX)), 2)
        if e["length"] <= NECK_LEN and e["padMin"] < w:
            w = max(e["padMin"], min(w, signal_floor))
        return round(w, 2)

    done = set()
    for phase in ("直线", "夹角"):
        for e in sorted(edges, key=lambda e: (e["rank"], round(e["length"], 3), e["net"], e["from"], e["to"])):
            key = (e["from"], e["to"])
            if key in done:
                continue
            w = width_of(e)
            cands = shapes(e["a"], e["b"], e["boxA"], e["boxB"], w)
            if phase == "直线":
                cands = [c for c in cands if c[0] == "直线"]
                if not cands or e["length"] > MAX_STRAIGHT:
                    continue
            elif e["length"] > MAX_ANGLED or (e["sameRef"] and e["length"] > SAME_REF_MAX):
                continue
            ok = []
            for k, (name, pts) in enumerate(cands):
                if _diag(pts) <= DIAG_LIMIT and obs.clear(e["net"], pts, w) is None:
                    ok.append((_bends(pts), round(_length(pts), 1), k, name, pts))
            if not ok:
                continue
            *_, ln, _, name, pts = min(ok)
            obs.add(e["net"], pts, w)
            done.add(key)
            tracks.append({"net": e["net"], "layer": 1, "width": w, "shape": name, "from": e["from"], "to": e["to"],
                           "lengthMil": ln, "points": [list(p) for p in pts], "trunk": e["trunk"]})
    for e in edges:
        if (e["from"], e["to"]) not in done:
            first = shapes(e["a"], e["b"], e["boxA"], e["boxB"], width_of(e))[0]
            reason = ("超出直连长度" if e["length"] > (MAX_STRAIGHT if first[0] == "直线" else MAX_ANGLED)
                      else obs.clear(e["net"], first[1], width_of(e)) or "各形状均有冲突或斜段过长")
            left.append({"net": e["net"], "from": e["from"], "to": e["to"], "lengthMm": round(e["length"] / MM, 2), "reason": reason,
                         "trunk": e["trunk"]})
    by_shape: dict[str, int] = {}
    for t in tracks:
        by_shape[t["shape"]] = by_shape.get(t["shape"], 0) + 1
    return {"tracks": tracks, "left": left,
            "stats": {"connections": len(edges), "direct": len(tracks), "straight": by_shape.get("直线", 0),
                      "angled": len(tracks) - by_shape.get("直线", 0), "byShape": by_shape, "toEngine": len(left)},
            "rules": {"clearMil": CLEAR, "edgeMil": round(EDGE, 1), "maxStraightMm": MAX_STRAIGHT / MM, "diagLimitMm": DIAG_LIMIT / MM,
                      "maxAngledMm": MAX_ANGLED / MM, "neckMm": NECK_LEN / MM}}


def shift(plan: dict, dx: float, dy: float) -> dict:
    """规划在板框坐标系内完成时，写回编辑器前平移到编辑器坐标。"""
    for t in plan["tracks"]:
        t["points"] = [[round(x + dx, 3), round(y + dy, 3)] for x, y in t["points"]]
    return plan


def verify_kept(tracks: list[dict], lines: list[dict], tol: float = 0.6) -> dict:
    """核对规划的直连线段在最终 PCB 中是否仍在。布线引擎在线段中间接出 T 形分支时，编辑器会把原线段拆成几段，
    所以按「同网络、同层、共线的走线是否覆盖整段」判断。lines：编辑器读回的走线。"""
    missing, total = [], 0
    for t in tracks:
        for i in range(len(t["points"]) - 1):
            a, b = tuple(t["points"][i]), tuple(t["points"][i + 1])
            total += 1
            L = math.dist(a, b)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            spans = []
            for l in lines:
                if l["net"] != t["net"] or l["layer"] != t.get("layer", 1):
                    continue
                p, q = (l["x0"], l["y0"]), (l["x1"], l["y1"])
                if _pt_line(p, a, ux, uy) > tol or _pt_line(q, a, ux, uy) > tol:
                    continue
                tp = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
                tq = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
                spans.append((min(tp, tq), max(tp, tq)))
            reach = 0.0
            for lo, hi in sorted(spans):
                if lo > reach + tol:
                    break
                reach = max(reach, hi)
            if reach < L - tol:
                missing.append(f"{t['net']} {t['from']}→{t['to']} 第 {i + 1} 段")
    return {"segments": total, "kept": total - len(missing), "missing": missing}


def _pt_line(p, a, ux, uy) -> float:
    """点到过 a、方向 (ux, uy) 的直线的距离。"""
    return abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux)
