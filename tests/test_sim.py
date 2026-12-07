"""电源网络仿真（ngspice）：参数解析、模型生成；装了 ngspice 时跑通三块示例板。"""
import json
import tempfile
import unittest
from pathlib import Path

from easyboard.design.spec import DesignSpec
from easyboard.sim import build_model, find_ngspice, parse_values, simulate

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ("stm32-min", "stm32-ldo", "ch340-usb-serial")


def load(name):
    return DesignSpec.load(ROOT / f"examples/{name}/spec.json"), json.loads((ROOT / f"tests/fixtures/{name}.parts.json").read_text(encoding="utf-8"))


class ParseTest(unittest.TestCase):
    def test_values(self):
        self.assertEqual(parse_values("5.1kΩ"), [5100.0])
        self.assertEqual(parse_values("1.8V~2.4V"), [1.8, 2.4])
        self.assertEqual(parse_values("1.1V@(800mA)"), [1.1, 0.8])
        self.assertAlmostEqual(parse_values("100nF")[0], 1e-7)
        self.assertEqual(parse_values("3.3V；5V"), [3.3, 5.0])


class ModelTest(unittest.TestCase):
    def test_ldo_model(self):
        spec, parts = load("stm32-ldo")
        m = build_model(spec, parts)
        self.assertIn("BU2", m["netlist"])            # 稳压器行为模型
        self.assertIn("Vdrv_U1_2", m["netlist"])      # PC13 驱动 LED，按点亮建模
        self.assertTrue(any("U1 没有供电电流参数" in a for a in m["assumptions"]))

    @unittest.skipUnless(find_ngspice(), "未安装 ngspice")
    def test_examples_pass(self):
        for name in EXAMPLES:
            spec, parts = load(name)
            with tempfile.TemporaryDirectory() as d:
                res = simulate(spec, parts, Path(d))
            self.assertTrue(res["ok"], (name, [c for c in res["checks"] if not c["ok"]]))
            if name == "stm32-ldo":
                head = next(c for c in res["checks"] if c["item"] == "U2 压差余量")
                self.assertIn("手册压差 1.1 V", head["message"])


if __name__ == "__main__":
    unittest.main()
