"""符号引脚名与手册引脚名的比对。

只接受同一含义的写法差异：大小写、末尾的「.」、符号里「主名-复用名」的写法（取主名）、USB 数据脚的常见别名、
地脚 VSS / GND 两种叫法（TPS、TOREX 等手册写 VSS，立创符号常写 GND）。
其余不一致都报告出来，由人核对手册与料号，不要改规格去迁就符号。
"""
from __future__ import annotations

ALIASES = {"UD+": "D+", "DP": "D+", "USBDP": "D+", "USB_DP": "D+", "D+": "D+",
           "UD-": "D-", "DM": "D-", "DN": "D-", "USBDM": "D-", "USB_DM": "D-", "D-": "D-",
           "VSS": "GND", "GND": "GND"}


def _canon(name: str) -> str:
    n = str(name).strip().upper().rstrip(".")
    if n in ALIASES:
        return ALIASES[n]
    if "-" in n[1:-1]:  # 「PA13-SWDIO」之类取主名；「D-」这种末尾的减号不拆
        n = n.split("-")[0]
    return ALIASES.get(n, n)


def pin_name_matches(symbol: str, datasheet: str) -> bool:
    return _canon(symbol) == _canon(datasheet)
