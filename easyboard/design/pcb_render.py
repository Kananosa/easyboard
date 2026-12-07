"""PCB 布局预览：PNG（给有视觉能力的模型直接看图）与文字示意图（给纯文本模型）。

数据来自编辑器读回的焊盘绝对坐标（mil），与实际工程一致。PNG 需要 matplotlib，缺失时只生成文字版。
"""
from __future__ import annotations

from pathlib import Path

from .ascii_view import Canvas
from .sch_layout import is_ground, is_power

MM = 0.0254


def render_png(pads: dict, board_mil: tuple[float, float], check: dict, path: Path, title: str = "") -> Path | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
    except ImportError:
        return None
    w, h = board_mil[0] * MM, board_mil[1] * MM
    fig, ax = plt.subplots(figsize=(10, 10 * h / w + 0.8), dpi=150)
    ax.add_patch(Rectangle((0, 0), w, h, fill=False, lw=2, ec="#b8860b"))
    for net, edges in check.get("ratsEdges", {}).items():
        for (x0, y0), (x1, y1) in edges:
            ax.plot([x0 * MM, x1 * MM], [y0 * MM, y1 * MM], lw=0.6, color="#999999", zorder=1)
    for ref, c in pads.items():
        b = check["rects"][ref]
        ax.add_patch(Rectangle((b[0] * MM, b[1] * MM), (b[2] - b[0]) * MM, (b[3] - b[1]) * MM, fill=False, lw=0.8, ls="--", ec="#555555"))
        ax.text(b[0] * MM, b[3] * MM + 0.3, ref, fontsize=8, color="#222222")
        for p in c["pads"]:
            pw, ph = (p["w"], p["h"]) if round((p.get("rot") or 0) / 90) % 2 == 0 else (p["h"], p["w"])
            color = "#d62728" if is_power(p["net"]) else "#222222" if is_ground(p["net"]) else "#1f77b4" if p["net"] else "#cccccc"
            ax.add_patch(Rectangle(((p["x"] - pw / 2) * MM, (p["y"] - ph / 2) * MM), pw * MM, ph * MM, color=color, zorder=2))
    bad = [r["id"] + " " + r["rule"] for r in check["rules"] if not r["ok"]]
    ax.set_title(f"{title}  ratsnest {check['ratsnestMm']} mm  " + ("all rules pass" if not bad else f"{len(bad)} rule(s) fail"), fontsize=10)
    ax.set_xlim(-1, w + 1)
    ax.set_ylim(-1, h + 1)
    ax.set_aspect("equal")
    ax.set_xlabel("mm  (red: power pad, black: ground pad, blue: signal pad, grey line: ratsnest)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def render_text(pads: dict, board_mil: tuple[float, float], check: dict, plan: dict | None = None) -> str:
    w, h = board_mil[0] * MM, board_mil[1] * MM
    cv = Canvas(0, 0, w, h, 1, 2)
    cv.rect(0, 0, w, h, "=", "‖", "#")
    for ref, b in check["rects"].items():
        cv.rect(b[0] * MM, b[1] * MM, b[2] * MM, b[3] * MM)
        cv.text(b[0] * MM + 0.5, (b[1] + b[3]) / 2 * MM, ref)
    rule_of = {p["ref"]: p.get("rule", "") for p in (plan or {}).get("placements", [])}
    lines = [f"PCB 布局示意（板框 {w:.0f}×{h:.0f} mm；1 字符≈1 mm，1 行≈2 mm，原点在左下，上方为 +Y）", "```", cv.render(), "```", "",
             "| 器件 | 中心 (mm) | 旋转 | 排布依据 |", "| --- | --- | --- | --- |"]
    for ref, c in sorted(pads.items()):
        lines.append(f"| {ref} | ({c['x'] * MM:.1f}, {c['y'] * MM:.1f}) | {c.get('rotation', 0)}° | {rule_of.get(ref, '')} |")
    lines += ["", "| 规则 | 内容 | 结果 | 数值 |", "| --- | --- | --- | --- |"]
    for r in check["rules"]:
        lines.append(f"| {r['id']} | {r['rule']} | {'通过' if r['ok'] else '不通过'} | {r['detail']} |")
    lines.append(f"\n飞线总长（各网络最小生成树）：{check['ratsnestMm']} mm")
    return "\n".join(lines) + "\n"


LAYER_COLOR = {1: "#d62728", 2: "#1f77b4"}


def render_routed_png(pads: dict, board_mil: tuple[float, float], routed: dict, pours: list[dict], path: Path,
                      title: str = "", direct: list[dict] | None = None, origin: tuple[float, float] = (0, 0),
                      fills: list | None = None) -> Path | None:
    """布线后的预览：顶层红、底层蓝，过孔为圆，覆铜区域为虚线框，直连线段加粗描边。坐标为编辑器坐标，origin 为板框左下角。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, Rectangle
    except ImportError:
        return None
    ox, oy = origin
    X = lambda v: (v - ox) * MM
    Y = lambda v: (v - oy) * MM
    w, h = board_mil[0] * MM, board_mil[1] * MM
    fig, ax = plt.subplots(figsize=(10, 10 * h / w + 0.8), dpi=150)
    ax.add_patch(Rectangle((0, 0), w, h, fill=False, lw=2, ec="#b8860b"))
    for q in pours:
        x0, y0, x1, y1 = q["rect"]
        ax.add_patch(Rectangle((X(x0), Y(y0)), (x1 - x0) * MM, (y1 - y0) * MM, fill=True, alpha=0.06,
                               color=LAYER_COLOR.get(q["layer"], "#888888"), lw=0))
        ax.add_patch(Rectangle((X(x0), Y(y0)), (x1 - x0) * MM, (y1 - y0) * MM, fill=False, ls=":", lw=0.8,
                               ec=LAYER_COLOR.get(q["layer"], "#888888")))
        ty = Y(y1) - 0.6 if q["layer"] == 1 else Y(y0) + 0.3  # 顶层标在左上，底层标在左下，避免重叠
        ax.text(X(x0) + 0.2, ty, f"{q['net']}/L{q['layer']}", fontsize=7, color=LAYER_COLOR.get(q["layer"], "#888888"))
    for layer, rings in fills or []:  # 实际铺出的铜皮：外框实线、孔虚线
        for k, ring in enumerate(rings):
            xs = [X(p[0]) for p in ring] + [X(ring[0][0])]
            ys = [Y(p[1]) for p in ring] + [Y(ring[0][1])]
            ax.plot(xs, ys, lw=0.4, ls="-" if k == 0 else ":", color=LAYER_COLOR.get(layer, "#888888"), alpha=0.5, zorder=1.5)
    for ref, c in pads.items():
        for p in c["pads"]:
            pw, ph = (p["w"], p["h"]) if round((p.get("rot") or 0) / 90) % 2 == 0 else (p["h"], p["w"])
            ax.add_patch(Rectangle((X(p["x"] - pw / 2), Y(p["y"] - ph / 2)), pw * MM, ph * MM, color="#b0b0b0", zorder=2))
        xs = [p["x"] for p in c["pads"]]
        ys = [p["y"] for p in c["pads"]]
        ax.text(X(min(xs)), Y(max(ys)) + 0.5, ref, fontsize=7, color="#222222", zorder=5)
    for l in sorted(routed.get("lines", []), key=lambda l: -l["layer"]):
        ax.plot([X(l["x0"]), X(l["x1"])], [Y(l["y0"]), Y(l["y1"])], lw=max(0.6, l["width"] * MM * 72 / 25.4 * 0.9),
                color=LAYER_COLOR.get(l["layer"], "#888888"), alpha=0.85, solid_capstyle="round", zorder=3 if l["layer"] == 1 else 2.5)
    for t in direct or []:
        pts = t["points"]
        ax.plot([X(p[0]) for p in pts], [Y(p[1]) for p in pts], lw=0.5, color="#000000", ls="--", zorder=4)
    for v in routed.get("vias", []):
        ax.add_patch(Circle((X(v["x"]), Y(v["y"])), (v.get("d") or 23.6) / 2 * MM, color="#2ca02c", zorder=4))
    ax.set_title(title, fontsize=10)
    ax.set_xlim(-1, w + 1)
    ax.set_ylim(-1, h + 1)
    ax.set_aspect("equal")
    ax.set_xlabel("mm  (red: top track, blue: bottom track, green: via, dashed black: fixed direct route, dotted box: pour)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path
