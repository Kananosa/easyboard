"""硬件计算器：把常用的电源、降额、寿命、死区公式做成固定程序，模型只给参数，不心算。

与电路模板（circuits.py）、仿真（sim.py）一样遵守「模型理解，程序计算并核对」：同样的参数得到同样的数。
每个计算都返回字典（供程序调用）并有对应的文字报告（供 `easyboard calc` 打印）。公式、适用条件和易错点见
skills/easyboard/references/hardware/ 下对应的知识条目，报告里写出条目编号。

计算器：
  buck        同步降压（CCM）：占空比、电感纹波与有效值、导通损耗、开关损耗、死区体二极管损耗、效率
  derate      降额核对：应力 / 额定值是否在推荐比例内
  ecap-life   铝电解电容寿命：纹波自热 + 每升高 10 °C 寿命减半
  deadtime    半桥死区时间下限与体二极管损耗

数值参数接受工程记法：100k、100u、25n、20m（毫）、1e5，可带单位字母（100kHz、20mΩ、25ns）。M 是兆，m 是毫。
"""
from __future__ import annotations

import math
import re

SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}


class CalcError(ValueError):
    """参数缺失、超出公式适用范围（如 DCM）时抛出，消息直接给用户看。"""


def si(x) -> float:
    """「100k」「25ns」「20mΩ」「1e5」→ 浮点数。"""
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("Hz", "").replace("ohm", "").rstrip("VAWFHΩs")
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([pnuµμmkKMG]?)", s)
    if not m:
        raise CalcError(f"无法识别数值「{x}」；写法如 100k、100u、25n、20m、1e5")
    return float(m[1]) * SI.get(m[2], 1.0)


def _need(p: dict, *names: str) -> list[float]:
    miss = [n for n in names if p.get(n) in (None, "")]
    if miss:
        raise CalcError("缺少参数：" + "、".join(miss))
    return [si(p[n]) for n in names]


# ---------------------------------------------------------------- 同步降压 ----
def buck(**p) -> dict:
    """同步降压变换器（CCM）的功率级核算。

    必填：vin、vout、iout、fsw、l、rds_hs、rds_ls、tr、tf（V、V、A、Hz、H、Ω、Ω、s、s）。
    选填：dcr（电感直流电阻 Ω）、p_other（其他损耗 W，如驱动、磁芯、控制）、deadtime（s）、vf_body（体二极管压降 V，默认 0.7）、
          qrr（C，体二极管反向恢复电荷）、cout、esr（输出电容 F、Ω，用于估算输出纹波）。

    公式（理想占空比 D = Vout / Vin，损耗核算沿用教科书约定；计入压降的实际占空比另行给出）：
      ΔI = Vout (1 − D) / (L fsw)                      电感电流纹波峰峰值
      IL,rms = √(Iout² + ΔI² / 12)                     三角波纹波叠加直流
      P_cond,HS = D · IL,rms² · Rds,HS，P_cond,LS = (1 − D) · IL,rms² · Rds,LS，P_DCR = IL,rms² · DCR
      P_sw = ½ Vin (I_valley · tr + I_peak · tf) fsw    开通在谷值电流、关断在峰值电流；
             简化式 ½ Vin Iout (tr + tf) fsw 把两处电流都取 Iout，笔试题常用，一并给出
      P_dt = Vf (I_valley + I_peak) · t_dead · fsw = 2 Vf Iout t_dead fsw     死区内体二极管导通
      P_qrr = Vin · Qrr · fsw
      η = Pout / (Pout + ΣP)
    """
    vin, vout, iout, fsw, l, rhs, rls, tr, tf = _need(p, "vin", "vout", "iout", "fsw", "l", "rds_hs", "rds_ls", "tr", "tf")
    dcr = si(p.get("dcr") or 0)
    p_other = si(p.get("p_other") or 0)
    t_dead = si(p.get("deadtime") or 0)
    vf = si(p.get("vf_body") or 0.7)
    qrr = si(p.get("qrr") or 0)
    if not 0 < vout < vin:
        raise CalcError(f"降压要求 0 < Vout < Vin（Vout={vout:g}，Vin={vin:g}）；Buck 输出不可能高于输入")
    d = vout / vin
    ripple = vout * (1 - d) / (l * fsw)
    i_peak, i_valley = iout + ripple / 2, iout - ripple / 2
    if i_valley <= 0:
        raise CalcError(f"电感电流谷值 {i_valley:.2f} A ≤ 0，已进入 DCM（负载电流 {iout:g} A < ΔI/2 = {ripple / 2:.2f} A），"
                        "CCM 公式不适用；加大电感或提高频率，或按 DCM 另算")
    i2 = iout ** 2 + ripple ** 2 / 12
    i_rms = math.sqrt(i2)
    p_hs, p_ls, p_dcr = d * i2 * rhs, (1 - d) * i2 * rls, i2 * dcr
    p_sw = 0.5 * vin * (i_valley * tr + i_peak * tf) * fsw
    p_sw_simple = 0.5 * vin * iout * (tr + tf) * fsw
    p_dt = 2 * vf * iout * t_dead * fsw
    p_qrr = vin * qrr * fsw
    p_cond = p_hs + p_ls
    p_loss = p_cond + p_dcr + p_sw + p_dt + p_qrr + p_other
    p_loss_simple = p_cond + p_dcr + p_sw_simple + p_dt + p_qrr + p_other
    pout = vout * iout
    r = {
        "d": d,
        "d_with_drops": (vout + iout * (rls + dcr)) / (vin - iout * (rhs - rls)),
        "ripple_pp_a": ripple, "ripple_ratio": ripple / iout, "i_peak_a": i_peak, "i_valley_a": i_valley, "il_rms_a": i_rms,
        "i_sat_min_a": 1.25 * i_peak,
        "p_cond_hs_w": p_hs, "p_cond_ls_w": p_ls, "p_cond_w": p_cond, "p_dcr_w": p_dcr,
        "p_sw_w": p_sw, "p_sw_simple_w": p_sw_simple, "p_deadtime_w": p_dt, "p_qrr_w": p_qrr, "p_other_w": p_other,
        "p_loss_w": p_loss, "p_loss_simple_w": p_loss_simple, "pout_w": pout,
        "efficiency": pout / (pout + p_loss), "efficiency_simple": pout / (pout + p_loss_simple),
        "notes": [],
    }
    if p.get("cout") is not None:
        cout, esr = si(p["cout"]), si(p.get("esr") or 0)
        r["vripple_pp_v"] = ripple / (8 * fsw * cout) + ripple * esr
        r["notes"].append("输出纹波 = ΔI/(8·fsw·C) + ΔI·ESR（峰峰值，两项直接相加偏保守）")
    if not 0.2 <= r["ripple_ratio"] <= 0.4:
        r["notes"].append(f"电感纹波比 ΔI/Iout = {r['ripple_ratio']:.0%}，常用取 20–40 %：偏大则峰值电流和 RMS 损耗大，偏小则电感体积大 [PWR-02]")
    r["notes"].append(f"电感饱和电流至少取峰值的 1.25 倍 = {r['i_sat_min_a']:.1f} A，并核对温升电流 ≥ IL,rms [CMP-05]")
    if t_dead == 0:
        r["notes"].append("未给 deadtime，死区体二极管损耗按 0 计；实际半桥必有死区，见 [PWR-04]")
    return r


def report_buck(r: dict) -> str:
    L = [
        f"占空比 D = {r['d']:.4f}（理想）；计入导通压降后约 {r['d_with_drops']:.4f}",
        f"电感纹波 ΔI = {r['ripple_pp_a']:.3f} A 峰峰（{r['ripple_ratio']:.0%} Iout），峰值 {r['i_peak_a']:.3f} A，谷值 {r['i_valley_a']:.3f} A（CCM）",
        f"电感电流有效值 IL,rms = {r['il_rms_a']:.4f} A",
        f"导通损耗：上管 {r['p_cond_hs_w']:.3f} W + 下管 {r['p_cond_ls_w']:.3f} W = {r['p_cond_w']:.3f} W"
        + (f"；电感 DCR {r['p_dcr_w']:.3f} W" if r["p_dcr_w"] else ""),
        f"上管开关损耗：{r['p_sw_w']:.3f} W（开通取谷值电流、关断取峰值电流）；简化式 ½·Vin·Iout·(tr+tf)·fsw = {r['p_sw_simple_w']:.3f} W",
    ]
    if r["p_deadtime_w"]:
        L.append(f"死区体二极管损耗 {r['p_deadtime_w']:.3f} W")
    if r["p_qrr_w"]:
        L.append(f"反向恢复损耗 {r['p_qrr_w']:.3f} W")
    if "vripple_pp_v" in r:
        L.append(f"输出纹波约 {r['vripple_pp_v'] * 1000:.1f} mV 峰峰")
    L.append(f"总损耗 {r['p_loss_w']:.3f} W（简化开关损耗 {r['p_loss_simple_w']:.3f} W），输出 {r['pout_w']:.0f} W")
    L.append(f"效率 η = {r['efficiency']:.2%}（简化 {r['efficiency_simple']:.2%}）")
    L += [f"注：{n}" for n in r["notes"]]
    return "\n".join(L)


# ---------------------------------------------------------------- 降额 ----
# 种类: (推荐的 应力/额定值 上限, 绝对上限或 None, 说明)。比例是工程经验值，公司规范与手册另有规定时以其为准；
# 电容 0.67 与电阻 0.5 与 sim.py 的核对一致（电容额定 ≥ 1.5 × 工作电压，电阻功耗 ≤ 额定 50 %），稳压器 0.67 与 circuits.choose_regulator 一致。
DERATING = {
    "mosfet-vds": (0.80, 0.90, "MOSFET 漏源电压，按含开关尖峰的实测峰值 [CMP-01]"),
    "diode-vr": (0.80, 0.90, "二极管反向电压，按含尖峰的峰值"),
    "cap-ceramic": (0.67, None, "陶瓷电容额定电压 ≥ 1.5 × 工作电压；高容值 X5R / X7R 还要看直流偏置下的容量 [CMP-07]"),
    "cap-aluminum": (0.80, 0.90, "铝电解电容额定电压；另须核对纹波电流与壳温 [CMP-03]"),
    "resistor-power": (0.50, None, "电阻功耗 ≤ 额定 50 %（环境温度高时再按降额曲线）"),
    "inductor-isat": (0.80, None, "电感峰值电流 ≤ 0.8 × 饱和电流（Isat ≥ 1.25 × 峰值）[CMP-05]"),
    "ldo-current": (0.67, None, "稳压器输出电流 ≤ 额定的 2/3"),
}


def derate(kind: str, rated, stress) -> dict:
    if kind not in DERATING:
        raise CalcError(f"未知种类「{kind}」；可用：{'、'.join(DERATING)}")
    rec, limit, why = DERATING[kind]
    if rated is None or stress is None:
        raise CalcError("缺少参数：rated=额定值 stress=实际应力（同单位）")
    rated, stress = si(rated), si(stress)
    if rated <= 0:
        raise CalcError("额定值必须大于 0")
    ratio = stress / rated
    verdict = "ok" if ratio <= rec else ("warn" if limit and ratio <= limit else "fail")
    return {"kind": kind, "ratio": ratio, "recommended": rec, "limit": limit, "verdict": verdict, "why": why,
            "need_rated": stress / rec}


def report_derate(r: dict) -> str:
    word = {"ok": "通过", "warn": "超过推荐值但未超上限，须说明理由并留证据", "fail": "不合格，换更高额定值的器件"}[r["verdict"]]
    lim = f"，绝对上限 {r['limit']:.0%}" if r["limit"] else ""
    return (f"{r['kind']}：应力 / 额定 = {r['ratio']:.1%}（推荐 ≤ {r['recommended']:.0%}{lim}）→ {word}\n"
            f"额定值至少取 {r['need_rated']:.4g}\n说明：{r['why']}（比例为经验值，公司规范与手册另有规定时以其为准）")


# ---------------------------------------------------------------- 铝电解寿命 ----
def ecap_life(**p) -> dict:
    """L = L0 · 2^((T0 − Tc) / 10)，Tc = Ta + ΔTcore，ΔTcore = Irms² · ESR · Rth（或直接给 dt_core）。

    l0：厂家标称寿命（h，如 105 °C 2000 h → l0=2000）；t0：标称温度（°C，默认 105）；ta：电容附近环境温度；
    irms：流过该电容的纹波电流有效值；esr：该纹波频率与温度下的 ESR；rth：壳 / 芯到环境的热阻（°C/W，手册给出，
    或由手册的「额定纹波电流下芯温升」换算）。厂家公式各有修正项和上限，以厂家技术资料为准，这里只做量级判断。
    """
    l0, t0, ta = _need({"l0": p.get("l0"), "t0": p.get("t0", 105), "ta": p.get("ta")}, "l0", "t0", "ta")
    if p.get("dt_core") is not None:
        dt = si(p["dt_core"])
    else:
        irms, esr, rth = _need(p, "irms", "esr", "rth")
        dt = irms ** 2 * esr * rth
    tc = ta + dt
    life = l0 * 2 ** ((t0 - tc) / 10)
    return {"dt_core_c": dt, "t_core_c": tc, "life_h": life, "life_years": life / 8760,
            "over_rating": tc > t0}


def report_ecap(r: dict) -> str:
    s = (f"纹波自热 ΔT = {r['dt_core_c']:.1f} °C，芯温 {r['t_core_c']:.1f} °C → 寿命约 {r['life_h']:.0f} h"
         f"（{r['life_years']:.1f} 年，连续工作）")
    if r["over_rating"]:
        s += "\n警告：芯温已超过标称温度，公式外推不可靠，换更高温度等级或更大纹波额定的电容 [CMP-03]"
    return s + "\n注：厂家通常对计算结果设上限并有修正项，以厂家技术资料为准 [CMP-03]"


# ---------------------------------------------------------------- 死区 ----
def deadtime(**p) -> dict:
    """死区下限：关断一侧必须完全关断后，另一侧才开始导通。

      t_dead ≥ (td_off,max + tf,max) − td_on,min + Δt_drv        再乘 (1 + margin)
    td_off、tf、td_on 取最高结温下的最坏值（手册多给 25 °C，关断延时随温度升高，须留余量）；
    Δt_drv 为上下管驱动通道传输延时之差（含驱动芯片、栅极电阻 RC 差异）。可选 io、fsw、vf_body 估算体二极管损耗。
    """
    td_off, tf, td_on = _need(p, "td_off", "tf", "td_on")
    drv = si(p.get("drv_mismatch") or 0)
    margin = si(p.get("margin") if p.get("margin") is not None else 0.3)
    raw = td_off + tf - td_on + drv
    t = max(raw, 0.0) * (1 + margin)
    r = {"raw_s": raw, "t_dead_s": t, "margin": margin, "notes": []}
    if raw <= 0:
        r["notes"].append("理论下限 ≤ 0（导通延时已覆盖关断时间），仍应设置非零死区；取驱动芯片最小死区或数百 ns 量级由实测定")
    if p.get("io") is not None and p.get("fsw") is not None:
        io, fsw, vf = si(p["io"]), si(p["fsw"]), si(p.get("vf_body") or 0.7)
        r["p_body_w"] = 2 * vf * io * t * fsw
        r["dead_ratio"] = t * fsw
    r["notes"].append("上线前必须用示波器看实际死区（开关节点波形、上下管栅极），并在最高结温、最大负载电流下复测 [PWR-04]")
    return r


def report_deadtime(r: dict) -> str:
    s = f"死区下限 {r['raw_s'] * 1e9:.0f} ns，加 {r['margin']:.0%} 裕量取 {r['t_dead_s'] * 1e9:.0f} ns"
    if "p_body_w" in r:
        s += f"\n体二极管导通损耗约 {r['p_body_w']:.3f} W，占开关周期 {r['dead_ratio']:.2%}（两次死区合计）"
    return s + "".join("\n注：" + n for n in r["notes"])


# ---------------------------------------------------------------- CLI 入口 ----
CALCS = {
    "buck": (buck, report_buck, "同步降压 CCM：D、ΔI、IL,rms、导通 / 开关损耗、效率。例：calc buck vin=200 vout=100 iout=10 fsw=100k l=100u rds_hs=20m rds_ls=20m tr=25n tf=15n p_other=2"),
    "derate": (None, None, "降额核对。例：calc derate mosfet-vds rated=650 stress=480（种类：" + "、".join(DERATING) + "）"),
    "ecap-life": (ecap_life, report_ecap, "铝电解寿命。例：calc ecap-life l0=2000 t0=105 ta=60 irms=1.2 esr=0.15 rth=12"),
    "deadtime": (deadtime, report_deadtime, "死区下限。例：calc deadtime td_off=60n tf=15n td_on=20n drv_mismatch=10n io=10 fsw=100k"),
}


def run(name: str, args: list[str]) -> str:
    if name not in CALCS:
        raise CalcError(f"未知计算器「{name}」；可用：{'、'.join(CALCS)}")
    if name == "derate":
        kind = args[0] if args and "=" not in args[0] else ""
        kv = dict(x.split("=", 1) for x in args[1:] if "=" in x)
        return report_derate(derate(kind, kv.get("rated"), kv.get("stress")))
    kv = dict(x.split("=", 1) for x in args if "=" in x)
    fn, rep, _ = CALCS[name]
    return rep(fn(**kv))
