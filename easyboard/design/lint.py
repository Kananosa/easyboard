"""设计规格检查：在运行前指出缺漏与不规范之处，使不同模型写出的规格得到同样的反馈。

结果分三级：error（会导致错误结果，必须改）、warn（会用保守默认值，建议补）、info（程序会自动推断）。
所有设计决定（排布、线宽、铺铜、布线）都由程序按固定规则给出，模型只通过规格影响结果。
"""
from __future__ import annotations

from .sch_layout import is_ground, is_power
from .spec import DesignSpec

IC_MIN_PINS = 3


def lint(spec: DesignSpec) -> list[dict]:
    out: list[dict] = []
    add = lambda level, code, msg: out.append({"level": level, "code": code, "message": msg})
    pins = spec.pins_by_ref()
    block_of = {r: n for n, rs in spec.blocks for r in rs}

    for net, ends in spec.nets.items():
        if len(ends) < 2:
            add("error", "L01", f"网络 {net} 只有 {len(ends)} 个端点，连不成线；检查是否漏写或引脚号写错")
    power = [n for n in spec.nets if is_power(n) or spec.net_props.get(n, {}).get("kind") == "power"]
    for n in power:
        if not spec.net_props.get(n, {}).get("currentMa"):
            add("warn", "L02", f"电源网络 {n} 未写 netProps.{n}.currentMa，线宽按电源下限 15 mil，不会分区铺铜；请按负载估算电流")
    if not any(is_ground(n) for n in spec.nets):
        add("error", "L03", "没有地网络（GND / AGND / VSS 等），无法铺地平面")
    for n in spec.nets:
        if not (is_power(n) or is_ground(n)) and n.upper() in ("VCC", "VDD", "POWER", "PWR") and n not in spec.net_props:
            add("warn", "L04", f"网络 {n} 像电源但未被识别，请在 netProps 里写 kind: power")

    ics = [r for r, ps in pins.items() if len(ps) >= IC_MIN_PINS]
    for r in ics:
        if r not in spec.pin_names and not r.upper().startswith(("J", "H", "P", "CN", "USB")):
            add("warn", "L05", f"芯片 {r} 未写 pinNames，无法按手册核对编辑器符号的引脚名")
    if spec.blocks:
        for r in pins:
            if r not in block_of:
                add("info", "L06", f"{r} 未归入任何功能块，将放入「其他」")
        for c, ps in pins.items():
            nets = set(ps.values())
            if len(ps) == 2 and any(is_ground(n) for n in nets) and any(is_power(n) for n in nets):
                pnet = next(n for n in nets if is_power(n))
                owners = [r for r in ics if pnet in pins[r].values() and not r.upper().startswith(("J", "H", "P"))]
                same_block = [r for r, ps2 in pins.items() if r != c and block_of.get(r) == block_of.get(c) and pnet in ps2.values()]
                if owners and not same_block:
                    add("warn", "L07", f"滤波电容 {c}（{pnet}）不在它所服务芯片 {owners} 的功能块里；人工审核时应与芯片放在一起")
    else:
        add("info", "L08", "未写 blocks，功能块由程序按连接关系推断（芯片 + 外围 + 滤波电容）")
    for n, g in spec.net_props.items():
        if g.get("pour") and float(g.get("currentMa") or 0) < 1000:
            add("info", "L10", f"{n} 写了 pour: true，但电流 < 1 A；电源铺铜一般只用于散热或大电流（程序会按稳压器功耗自动判断），确认是否需要")
    from .power import power_tree
    tree = power_tree(spec)
    for c in tree["checks"]:
        add("warn", "L11", c["message"])
    for n, r in tree["rails"].items():
        conns = [x for x in r["loads"] if x.upper().startswith(("J", "H", "P", "CN", "USB"))]
        if conns and not (spec.net_props.get(n) or {}).get("source"):
            add("info", "L12", f"{n} 取 {r['source']} 为来源，{conns} 视为对外输出；不对时在 netProps.{n}.source 指定")
    if not spec.board_auto and min(spec.board_mm) <= 0:
        add("error", "L09", "固定板框尺寸无效")
    return out


def summarize(items: list[dict]) -> str:
    c = {k: sum(1 for i in items if i["level"] == k) for k in ("error", "warn", "info")}
    return f"错误 {c['error']}、建议 {c['warn']}、提示 {c['info']}"
