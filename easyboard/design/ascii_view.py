"""文字示意图：把原理图排布 / PCB 布局画成字符图，并附结构化清单，供没有图像能力的模型理解排布。

原理图：横向 1 字符 = 10 单位（约 100 mil），纵向 1 行 = 20 单位（字符高约为宽的两倍，比例接近真实）。
PCB：横向 1 字符 = 1 mm，纵向 1 行 = 2 mm。上方为 Y 大的一侧。
"""
from __future__ import annotations

import unicodedata

from .sch_layout import REGIONS, footprint, rotate_geom

TITLE_BLOCK = (460, 10, 1160, 190)


class Canvas:
    def __init__(self, x0: float, y0: float, x1: float, y1: float, sx: float, sy: float):
        self.x0, self.y1, self.sx, self.sy = x0, y1, sx, sy
        self.w = int((x1 - x0) / sx) + 1
        self.h = int((y1 - y0) / sy) + 1
        self.g = [[" "] * self.w for _ in range(self.h)]

    def cell(self, x: float, y: float) -> tuple[int, int]:
        return int(round((x - self.x0) / self.sx)), int(round((self.y1 - y) / self.sy))

    def put(self, c: int, r: int, ch: str) -> None:
        if 0 <= r < self.h and 0 <= c < self.w:
            self.g[r][c] = ch

    def text(self, x: float, y: float, s: str) -> None:
        """中日韩字符在等宽字体中占两格：写入字符后把下一格置空，保持各行对齐。"""
        c, r = self.cell(x, y)
        for ch in s:
            self.put(c, r, ch)
            if unicodedata.east_asian_width(ch) in ("W", "F"):
                self.put(c + 1, r, "")
                c += 2
            else:
                c += 1

    def rect(self, x0: float, y0: float, x1: float, y1: float, h: str = "-", v: str = "|", corner: str = "+") -> None:
        c0, r1 = self.cell(x0, y0)
        c1, r0 = self.cell(x1, y1)
        for c in range(c0, c1 + 1):
            self.put(c, r0, h)
            self.put(c, r1, h)
        for r in range(r0, r1 + 1):
            self.put(c0, r, v)
            self.put(c1, r, v)
        for c, r in ((c0, r0), (c1, r0), (c0, r1), (c1, r1)):
            self.put(c, r, corner)

    def render(self) -> str:
        return "\n".join("".join(row).rstrip() for row in self.g)


def schematic_ascii(page: dict, geom: dict[str, dict], pins: dict[str, dict[str, str]]) -> str:
    """1 字符 = 10 单位，1 行 = 10 单位（一个引脚间距），只画分区覆盖的范围。"""
    zs = page["zones"] or [{"x": 0, "y": 0, "width": 1170, "height": 820}]
    x0 = min(z["x"] for z in zs) - 60
    x1 = max(z["x"] + z["width"] for z in zs) + 60
    y0 = min(z["y"] for z in zs) - 20
    y1 = max(z["y"] + z["height"] for z in zs) + 10
    cv = Canvas(x0, y0, x1, y1, 10, 10)
    cv.rect(*TITLE_BLOCK, h=".", v=".", corner=".")
    cv.text(TITLE_BLOCK[0] + 20, 110, "[标题栏]")
    for z in page["zones"]:
        cv.rect(z["x"], z["y"], z["x"] + z["width"], z["y"] + z["height"], "=", "‖", "#")
        cv.text(z["x"] + 15, z["y"] + z["height"] - 10, f" {z['title']} ")
    for p in page["parts"]:
        g = rotate_geom(geom[p["ref"]], p["rotation"])
        bb = g["fullBBox"]
        cv.rect(p["x"] + bb["minX"], p["y"] + bb["minY"], p["x"] + bb["maxX"], p["y"] + bb["maxY"])
        cv.text(p["x"] + bb["minX"] + 10, p["y"] + (bb["minY"] + bb["maxY"]) / 2, p["ref"])
    for w in page.get("wires", []):  # 导线：横 - 竖 |；带网络名的为接口标签 [名称]
        pts = w["line"]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            c0, r0 = cv.cell(x0, y0)
            c1, r1 = cv.cell(x1, y1)
            if r0 == r1:
                for c in range(min(c0, c1), max(c0, c1) + 1):
                    cv.put(c, r0, "-")
            else:
                for r in range(min(r0, r1), max(r0, r1) + 1):
                    cv.put(c0, r, "|")
        if w.get("net"):
            (x0, y0), (x1, y1) = pts[0], pts[-1]
            lx = max(x0, x1) + 10 if x1 >= x0 else min(x0, x1) - 10 * (len(w["net"]) + 2)
            cv.text(lx, y1, f"[{w['net']}]")
    for f in page.get("flags", []):  # 电源 ^网络名，地 ⊥
        cv.text(f["x"], f["y"], "^" + f["net"] if f["type"] == "Power" else "⊥")

    legend = "图例：- | 导线；^3V3 电源符号；⊥ 地符号；[名称] 跨功能块的网络标签"
    lines = [f"原理图示意（图页 {page['name']}；1 字符≈100 mil，1 行≈100 mil（一个引脚间距），上方为图纸上方）", legend, "```", cv.render(), "```", "",
             "| 分区 | 器件 | 位置 (x, y) | 旋转 | 各侧引脚 → 网络 |", "| --- | --- | --- | --- | --- |"]
    zone_of = {}
    for z in page["zones"]:
        for p in page["parts"]:
            if z["x"] <= p["x"] <= z["x"] + z["width"] and z["y"] <= p["y"] <= z["y"] + z["height"]:
                zone_of.setdefault(p["ref"], z["title"])
    for p in page["parts"]:
        g = rotate_geom(geom[p["ref"]], p["rotation"])
        sides: dict[str, list[str]] = {}
        for q in g["pins"]:
            net = pins.get(p["ref"], {}).get(str(q["pinNumber"]))
            if net:
                sides.setdefault(q["side"], []).append(f"{q['pinNumber']}:{net}")
        desc = "；".join(f"{s} {', '.join(v)}" for s, v in sorted(sides.items()))
        lines.append(f"| {zone_of.get(p['ref'], '-')} | {p['ref']} | ({p['x']}, {p['y']}) | {p['rotation']}° | {desc} |")
    return "\n".join(lines) + "\n"


def pcb_ascii(components: list[dict], board_mil: tuple[float, float], sizes_mm: dict[str, tuple[float, float]] | None = None,
              notes: list[str] | None = None) -> str:
    """components: [{ref, x, y, rotation}]（mil）；sizes_mm: 位号 → (宽, 高) 毫米，缺省按 2×1 mm。"""
    w_mm, h_mm = board_mil[0] * 0.0254, board_mil[1] * 0.0254
    cv = Canvas(0, 0, w_mm, h_mm, 1, 2)
    cv.rect(0, 0, w_mm, h_mm, "=", "‖", "#")
    rows = ["| 器件 | 中心 (mm) | 旋转 |", "| --- | --- | --- |"]
    for c in sorted(components, key=lambda c: c["ref"]):
        x, y = c["x"] * 0.0254, c["y"] * 0.0254
        sw, sh = (sizes_mm or {}).get(c["ref"], (2.0, 1.0))
        if c.get("rotation") in (90, 270):
            sw, sh = sh, sw
        cv.rect(x - sw / 2, y - sh / 2, x + sw / 2, y + sh / 2)
        cv.text(x - sw / 2 + 1, y, c["ref"])
        rows.append(f"| {c['ref']} | ({x:.1f}, {y:.1f}) | {c.get('rotation', 0)}° |")
    out = [f"PCB 布局示意（板框 {w_mm:.0f}×{h_mm:.0f} mm；1 字符≈1 mm，1 行≈2 mm，原点在左下）", "```", cv.render(), "```", ""] + rows
    if notes:
        out += [""] + [f"- {n}" for n in notes]
    return "\n".join(out) + "\n"
