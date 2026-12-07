"""基本电路模板：按参数计算元件值，生成器件、网络与功能块，写入设计规格。

模型只需选模板、给几个参数；数值计算、选型（已核对的立创基础库器件）、引脚连接由程序完成，换模型结果相同。
所有器件编号均已用 `easyboard parts` / `easyboard pins` 核对（2026-12-06）。不在表里的阻值按厚声 0402 命名规则
给出型号（0402WGF<EIA 代码>TCE），需用 `easyboard parts` 核对后再用。

模板：led、pullup、pulldown、button、reset、crystal、divider、nmos-switch、regulator。
电源（regulator）按输入电压范围、输出电压、电流与散热自动在线性稳压器与降压芯片之间选择，见 choose_regulator。
"""
from __future__ import annotations

import math

# ---------------------------------------------------------------- 已核对器件 ----
R0402 = {100: "C25076", 1000: "C11702", 2200: "C25879", 4700: "C25900", 5100: "C25905", 10000: "C25744"}
C0402 = {20e-12: "C1554", 22e-12: "C1555", 10e-9: "C15195", 100e-9: "C1525", 1e-6: "C52923"}
C_BULK = {10e-6: "C15850", 22e-6: "C45783"}          # 0805
LED_RED = "C2286"            # KT-0603R，1 = A，2 = K，Vf 1.8–2.4 V，20 mA
NMOS = "C20917"              # AO3400A SOT-23，1 = G，2 = S，3 = D，30 V 5.7 A
SCHOTTKY = "C2480"           # SS14 SMA，1 = K，2 = A，40 V 1 A
BUTTON = "C318884"           # TS-1187A 5.1×5.1 mm，1 / 2 与 3 / 4 两组（按符号 A B / C D）
XTAL_8M = ("C12674", 20e-12)  # 8 MHz HC-49S-SMD，负载电容 20 pF，1 / 2 为晶体两端

# 稳压器（立创参数）：vin_max V、imax A、压差 (V, @A)、封装热阻估算 θJA °C/W、引脚
REGULATORS = {
    "XC6206P332MR": {"lcsc": "C5446", "kind": "ldo", "vout": 3.3, "vin_max": 6.0, "imax": 0.2, "dropout": None, "theta": 250,
                     "pins": {"in": "3", "out": "2", "gnd": "1"}, "basic": True},
    "ME6211C33M5G-N": {"lcsc": "C82942", "kind": "ldo", "vout": 3.3, "vin_max": 6.0, "imax": 0.5, "dropout": (0.12, 0.1), "theta": 250,
                       "pins": {"in": "1", "gnd": "2", "en": "3", "out": "5"}, "basic": False},
    "AP2112K-3.3TRG1": {"lcsc": "C51118", "kind": "ldo", "vout": 3.3, "vin_max": 6.0, "imax": 0.6, "dropout": (0.25, 0.6), "theta": 250,
                        "pins": {"in": "1", "gnd": "2", "en": "3", "out": "5"}, "basic": False},
    "RT9013-33GB": {"lcsc": "C47773", "kind": "ldo", "vout": 3.3, "vin_max": 5.5, "imax": 0.5, "dropout": (0.4, 0.5), "theta": 250,
                    "pins": {"in": "1", "gnd": "2", "en": "3", "out": "5"}, "basic": False},
    "AMS1117-3.3": {"lcsc": "C6186", "kind": "ldo", "vout": 3.3, "vin_max": 15.0, "imax": 1.0, "dropout": (1.1, 0.8), "theta": 135,
                    "pins": {"in": "3", "out": "2", "gnd": "1"}, "basic": True, "bipolar": True},
    "SY8089AAAC": {"lcsc": "C78988", "kind": "buck", "vin_min": 2.7, "vin_max": 5.5, "imax": 2.0,
                   "pins": {"en": "1", "gnd": "2", "lx": "3", "in": "4", "fb": "5"}},
    "TPS563201DDCR": {"lcsc": "C116592", "kind": "buck", "vin_min": 4.5, "vin_max": 17.0, "imax": 3.0,
                      "pins": {"gnd": "1", "sw": "2", "in": "3", "fb": "4", "en": "5", "bst": "6"}},
}
T_AMBIENT, T_J_LIMIT, MARGIN = 25.0, 100.0, 0.15   # 压差之外再留 0.15 V


def choose_regulator(vin: float, vout: float, iout_ma: float, vin_min: float | None = None, ta: float = T_AMBIENT) -> dict:
    """在线性稳压器与降压芯片之间选。
    线性：Vin 上限 ≤ 器件耐压；额定电流 ≥ 1.5 × Iout；最低输入 − Vout ≥ 压差（按电流折算）+ 0.15 V；结温 = Ta + (Vin − Vout)·I·θJA ≤ 100 °C。
    满足的器件里优先基础库，其次额定电流小的（静态电流与成本通常更低）。都不满足时选降压芯片（输入范围覆盖、额定电流 ≥ 1.5 × Iout）。
    返回 {choice, kind, reasons: [每个候选的判断]}。"""
    vin_min = vin_min if vin_min is not None else vin * 0.9
    i = iout_ma / 1000
    reasons, ok = [], []
    for name, r in REGULATORS.items():
        if r["kind"] != "ldo" or abs(r["vout"] - vout) > 0.05:
            continue
        why = []
        if vin > r["vin_max"]:
            why.append(f"输入 {vin:g} V 超过耐压 {r['vin_max']:g} V")
        if r["imax"] < 1.5 * i:
            why.append(f"额定 {r['imax'] * 1000:.0f} mA < 1.5 × {iout_ma:.0f} mA")
        if r["dropout"]:
            # CMOS 低压差稳压器压差随电流近似线性；双极型（AMS1117 等）小电流时压差也接近手册值，不折算
            need = (r["dropout"][0] if r.get("bipolar") else r["dropout"][0] * min(1.0, i / r["dropout"][1])) + MARGIN
        else:
            need = 0.5  # 手册未给压差：按 0.5 V 保守估
        if vin_min - vout < need:
            why.append(f"最低输入 {vin_min:g} V 时余量 {vin_min - vout:.2f} V < 需要 {need:.2f} V")
        tj = ta + (vin - vout) * i * r["theta"]
        if tj > T_J_LIMIT:
            why.append(f"功耗 {(vin - vout) * i:.2f} W，结温约 {tj:.0f} °C > {T_J_LIMIT:g} °C")
        reasons.append(f"{name}：" + ("可用" if not why else "；".join(why)))
        if not why:
            ok.append((not r.get("basic"), r["imax"], name))
    if ok:
        name = min(ok)[2]
        return {"choice": name, "kind": "ldo", "reasons": reasons}
    for name, r in REGULATORS.items():
        if r["kind"] == "buck" and r["vin_min"] <= vin_min and vin <= r["vin_max"] and r["imax"] >= 1.5 * i:
            reasons.append(f"{name}：降压，输入 {r['vin_min']:g}–{r['vin_max']:g} V，{r['imax']:g} A")
            return {"choice": name, "kind": "buck", "reasons": reasons}
    return {"choice": None, "kind": None, "reasons": reasons + ["没有合适的器件，需扩充候选"]}


# ---------------------------------------------------------------- 计算 ----
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]


def e24(x: float, up: bool = True) -> float:
    """取 E24 标准值：up=True 取不小于 x 的最小值，否则取最近值。"""
    dec = 10 ** math.floor(math.log10(x))
    vals = [v * dec for v in E24] + [10 * dec]
    if up:
        return round(min(v for v in vals if v >= x * 0.999), 6)
    return round(min(vals, key=lambda v: abs(v - x)), 6)


def r0402(ohm: float) -> dict:
    """电阻：已核对的直接给编号；否则按厚声命名规则给型号，待核对。"""
    if ohm in R0402:
        return {"lcsc": R0402[ohm]}
    exp = math.floor(math.log10(ohm)) - 2
    code = (f"{ohm / 10 ** exp:.0f}" + str(exp)) if exp >= 0 else f"{ohm:.0f}J"
    return {"lcsc": None, "mpn": f"0402WGF{code}TCE", "todo": f"{_fmt(ohm, 'Ω')} 0402 电阻未核对，运行 easyboard parts 查 0402WGF{code}TCE"}


def _fmt(v: float, unit: str) -> str:
    for k, s in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if abs(v) >= k:
            return f"{v / k:g}{s}{unit}"
    return f"{v:g}{unit}"


# ---------------------------------------------------------------- 模板 ----
class Fragment:
    def __init__(self, spec: dict, block: str):
        self.spec, self.block = spec, block
        self.parts, self.nets, self.notes, self.todo, self.net_props = [], {}, [], [], {}

    def ref(self, prefix: str) -> str:
        used = {p["ref"] for p in self.spec.get("parts", [])} | {p["ref"] for p in self.parts}
        n = 1
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"

    def part(self, prefix: str, lcsc: str | None, value: str = "", **extra) -> str:
        r = self.ref(prefix)
        item = {"ref": r, "lcsc": lcsc or "C0"}
        if extra.get("todo"):
            self.todo.append(f"{r}：{extra['todo']}")
        self.parts.append(item)
        if value:
            self.notes.append(f"{r} = {value}")
        return r

    def net(self, name: str, *pins: str) -> None:
        self.nets.setdefault(name, [])
        self.nets[name] += [p for p in pins if p not in self.nets[name]]

    def unique_net(self, base: str) -> str:
        used = set(self.spec.get("nets", {})) | set(self.nets)
        if base not in used:
            return base
        n = 2
        while f"{base}{n}" in used:
            n += 1
        return f"{base}{n}"


def _ground(spec: dict) -> str:
    return next((n for n in spec.get("nets", {}) if n.upper().startswith(("GND", "VSS"))), "GND")


def t_led(spec, pin: str = "", supply: str = "3V3", vsupply: float = 3.3, current_ma: float = 2.0, active: str = "low", **_):
    """指示灯：R = (V − Vf) / I，Vf 取 2.0 V，向上取 E24。active=low：电源 → LED → R → 引脚（引脚输出低点亮）；
    high：引脚 → R → LED → 地；没有 pin 时为电源指示灯（电源 → LED → R → 地）。"""
    f = Fragment(spec, "指示灯")
    r_val = e24((vsupply - 2.0) / (current_ma / 1000))
    led = f.part("LED", LED_RED)
    rv = r0402(r_val)
    res = f.part("R", rv["lcsc"], _fmt(r_val, "Ω"), todo=rv.get("todo"))
    k = f.unique_net("LED_K")
    gnd = _ground(spec)
    if not pin or active == "low":
        f.net(supply, f"{led}.1")
        f.net(k, f"{led}.2", f"{res}.1")
        f.net(gnd if not pin else f.unique_net("LED_DRV"), f"{res}.2", *([pin] if pin else []))
    else:
        f.net(f.unique_net("LED_DRV"), pin, f"{res}.1")
        f.net(k, f"{res}.2", f"{led}.1")
        f.net(gnd, f"{led}.2")
    i = (vsupply - 2.0) / r_val
    f.notes.append(f"电流 ({vsupply:g} − 2.0) / {_fmt(r_val, 'Ω')} ≈ {i * 1000:.1f} mA，电阻功耗 {i * i * r_val * 1000:.2f} mW")
    return f


def t_pull(spec, pin: str, supply: str = "3V3", value: float = 10000, kind: str = "up", **_):
    """上拉 / 下拉：通用 10 kΩ；I²C 100 kHz 用 4.7 kΩ、400 kHz 用 2.2 kΩ（value=4700 / 2200）。"""
    f = Fragment(spec, "上拉 / 下拉")
    rv = r0402(float(value))
    r = f.part("R", rv["lcsc"], _fmt(float(value), "Ω"), todo=rv.get("todo"))
    sig = f.unique_net(f"{pin.replace('.', '_')}_NET")
    f.net(sig, pin, f"{r}.1")
    f.net(supply if kind == "up" else _ground(spec), f"{r}.2")
    return f


def t_button(spec, pin: str, supply: str = "3V3", internal_pullup: str = "no", debounce: str = "yes", **_):
    """按键：按下接地；外部 10 kΩ 上拉（芯片有内部上拉时可省）；100 nF 消抖，τ = 10 kΩ × 100 nF = 1 ms。"""
    f = Fragment(spec, "按键")
    sw = f.part("SW", BUTTON)
    sig = f.unique_net("BTN")
    f.net(sig, pin, f"{sw}.1")
    f.net(_ground(spec), f"{sw}.3")
    if internal_pullup != "yes":
        r = f.part("R", R0402[10000], "10kΩ")
        f.net(sig, f"{r}.1")
        f.net(supply, f"{r}.2")
    if debounce == "yes":
        c = f.part("C", C0402[100e-9], "100nF")
        f.net(sig, f"{c}.1")
        f.net(_ground(spec), f"{c}.2")
        f.notes.append("消抖时间常数 10 kΩ × 100 nF = 1 ms")
    return f


def t_reset(spec, pin: str, supply: str = "3V3", button: str = "yes", **_):
    """复位：10 kΩ 上拉 + 100 nF 到地（上电延时约 1 ms），可选复位按键。"""
    f = Fragment(spec, "复位")
    sig = f.unique_net("NRST")
    r = f.part("R", R0402[10000], "10kΩ")
    c = f.part("C", C0402[100e-9], "100nF")
    f.net(sig, pin, f"{r}.1", f"{c}.1")
    f.net(supply, f"{r}.2")
    f.net(_ground(spec), f"{c}.2")
    if button == "yes":
        sw = f.part("SW", BUTTON)
        f.net(sig, f"{sw}.1")
        f.net(_ground(spec), f"{sw}.3")
    return f


def t_crystal(spec, pin_in: str, pin_out: str, stray_pf: float = 4.0, **_):
    """无源晶振：两只负载电容 C = 2 × (CL − C杂散)，CL 取自晶振参数（8 MHz C12674：20 pF），杂散取 4 pF，取最近 E24。"""
    f = Fragment(spec, "晶振")
    lcsc, cl = XTAL_8M
    x = f.part("X", lcsc, "8MHz")
    c_val = 2 * (cl - stray_pf * 1e-12)
    c_std = min(C0402, key=lambda v: abs(v - c_val) if v < 1e-9 else 1)
    c1 = f.part("C", C0402[c_std], _fmt(c_std, "F"))
    c2 = f.part("C", C0402[c_std], _fmt(c_std, "F"))
    n1, n2 = f.unique_net("OSC_IN"), f.unique_net("OSC_OUT")
    f.net(n1, pin_in, f"{x}.1", f"{c1}.1")
    f.net(n2, pin_out, f"{x}.2", f"{c2}.1")
    f.net(_ground(spec), f"{c1}.2", f"{c2}.2")
    f.notes.append(f"负载电容 2 × ({cl * 1e12:g} − {stray_pf:g}) pF = {c_val * 1e12:.0f} pF；晶振尽量靠近芯片，下方不走信号")
    if abs(c_std - c_val) / c_val > 0.1:
        want = e24(c_val * 1e12, up=False)
        for r in (c1, c2):
            f.todo.append(f"{r}：需约 {want:g} pF（已核对的只有 20 / 22 pF，暂放 {_fmt(c_std, 'F')}），用 easyboard parts 核对 0402 C0G {want:g}pF 后替换")
    return f


def t_divider(spec, source: str, pin: str, vin_max: float = 5.0, vadc_max: float = 3.0, total_k: float = 100.0, **_):
    """分压采样：比例 k = Vadc / Vin，R1 + R2 ≈ total_k，R2 取 E24 最近值，并联 100 nF 滤波（模数采样保持电容充电）。"""
    f = Fragment(spec, "分压采样")
    k = vadc_max / vin_max
    r2 = e24(total_k * 1000 * k, up=False)
    r1 = e24(r2 * (1 - k) / k)
    v_out = vin_max * r2 / (r1 + r2)
    a, b = r0402(r1), r0402(r2)
    ra = f.part("R", a["lcsc"], _fmt(r1, "Ω"), todo=a.get("todo"))
    rb = f.part("R", b["lcsc"], _fmt(r2, "Ω"), todo=b.get("todo"))
    c = f.part("C", C0402[100e-9], "100nF")
    node = f.unique_net("ADC_DIV")
    f.net(source, f"{ra}.1")
    f.net(node, f"{ra}.2", f"{rb}.1", f"{c}.1", pin)
    f.net(_ground(spec), f"{rb}.2", f"{c}.2")
    f.notes.append(f"R1 {_fmt(r1, 'Ω')}、R2 {_fmt(r2, 'Ω')}：Vin {vin_max:g} V 时采样点 {v_out:.2f} V（≤ {vadc_max:g} V）")
    return f


def t_nmos_switch(spec, pin: str, load_supply: str = "5V", inductive: str = "no", **_):
    """低边开关：AO3400A；栅极串 100 Ω（抑制振铃）、10 kΩ 下拉（上电时保持关断）；感性负载加 SS14 续流二极管。
    负载两端引到排针由用户接（网络 LOAD_P 接电源、LOAD_N 接漏极）。"""
    f = Fragment(spec, "负载开关")
    q = f.part("Q", NMOS)
    rg = f.part("R", R0402[100], "100Ω")
    rpd = f.part("R", R0402[10000], "10kΩ")
    gate, drv, drain = f.unique_net("Q_G"), f.unique_net("Q_DRV"), f.unique_net("LOAD_N")
    f.net(drv, pin, f"{rg}.1")
    f.net(gate, f"{rg}.2", f"{rpd}.1", f"{q}.1")
    f.net(_ground(spec), f"{rpd}.2", f"{q}.2")
    f.net(drain, f"{q}.3")
    if inductive == "yes":
        d = f.part("D", SCHOTTKY)
        f.net(drain, f"{d}.2")
        f.net(load_supply, f"{d}.1")
        f.notes.append("感性负载：SS14 续流二极管阴极接电源、阳极接漏极")
    f.notes.append(f"负载接在 {load_supply} 与 {drain} 之间；AO3400A 30 V / 5.7 A")
    return f


def t_regulator(spec, vin_net: str = "5V", vout_net: str = "3V3", vin: float = 5.0, vin_min: float | None = None,
                vout: float = 3.3, current_ma: float = 300, **_):
    """电源：按 choose_regulator 选线性稳压器或降压芯片。线性稳压器输入、输出各 1 µF（陶瓷电容稳定，CMOS 低压差稳压器推荐值），
    使能脚接输入。降压芯片需电感与反馈分压，按其手册设计，本模板先给出选型与理由。"""
    f = Fragment(spec, "电源")
    sel = choose_regulator(vin, vout, current_ma, vin_min)
    f.notes += sel["reasons"]
    if sel["kind"] != "ldo":
        f.todo.append(f"选型结果为 {sel['choice']}（{sel['kind']}）：降压电路需按手册加电感与反馈分压，模板暂未自动生成")
        return f
    r = REGULATORS[sel["choice"]]
    u = f.part("U", r["lcsc"], sel["choice"])
    cin = f.part("C", C0402[1e-6], "1uF")
    cout = f.part("C", C0402[1e-6], "1uF")
    pins = r["pins"]
    f.net(vin_net, f"{u}.{pins['in']}", f"{cin}.1", *([f"{u}.{pins['en']}"] if "en" in pins else []))
    f.net(vout_net, f"{u}.{pins['out']}", f"{cout}.1")
    f.net(_ground(spec), f"{u}.{pins['gnd']}", f"{cin}.2", f"{cout}.2")
    f.net_props = {vin_net: {"kind": "power", "voltageV": vin}, vout_net: {"kind": "power", "voltageV": vout, "currentMa": current_ma}}
    f.notes.append(f"选用 {sel['choice']}（{r['lcsc']}）")
    return f


TEMPLATES = {"led": t_led, "pullup": lambda s, **k: t_pull(s, kind="up", **k), "pulldown": lambda s, **k: t_pull(s, kind="down", **k),
             "button": t_button, "reset": t_reset, "crystal": t_crystal, "divider": t_divider, "nmos-switch": t_nmos_switch,
             "regulator": t_regulator}
DOCS = {"led": t_led.__doc__, "pullup": t_pull.__doc__, "pulldown": t_pull.__doc__, "button": t_button.__doc__, "reset": t_reset.__doc__,
        "crystal": t_crystal.__doc__, "divider": t_divider.__doc__, "nmos-switch": t_nmos_switch.__doc__, "regulator": t_regulator.__doc__}


def apply(spec: dict, f: Fragment) -> dict:
    """把模板生成的器件、网络、功能块、网络属性并入规格（字典）。"""
    spec.setdefault("parts", []).extend(f.parts)
    nets = spec.setdefault("nets", {})
    for n, pins in f.nets.items():
        nets.setdefault(n, [])
        nets[n] += [p for p in pins if p not in nets[n]]
    blocks = spec.setdefault("blocks", [])
    name = f.block
    while any(b["name"] == name for b in blocks):
        name += "*"
    blocks.append({"name": name, "refs": [p["ref"] for p in f.parts]})
    for n, g in f.net_props.items():
        spec.setdefault("netProps", {}).setdefault(n, {}).update({k: v for k, v in g.items() if k not in spec["netProps"][n]})
    return spec
