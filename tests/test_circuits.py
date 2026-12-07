"""电路库：数值计算、电源选型、模板生成的规格合法且电源树正确。"""
import copy
import json
import unittest
from pathlib import Path

from easyboard.circuits import TEMPLATES, apply, choose_regulator, e24, e24_pair, t_buck
from easyboard.design.lint import lint
from easyboard.design.power import power_tree
from easyboard.design.spec import DesignSpec

ROOT = Path(__file__).resolve().parents[1]
BASE = json.loads((ROOT / "examples/stm32-min/spec.json").read_text(encoding="utf-8"))


def build(*steps):
    spec = copy.deepcopy(BASE)
    for name, kw in steps:
        apply(spec, TEMPLATES[name](spec, **kw))
    return spec


class CalcTest(unittest.TestCase):
    def test_e24(self):
        self.assertEqual(e24(4560), 4700)
        self.assertEqual(e24(650), 680)
        r1, r2, err = e24_pair(5 / 0.596 - 1)
        self.assertLess(abs(err), 0.01)

    def test_regulator_choice(self):
        self.assertEqual(choose_regulator(5, 3.3, 300, 4.4)["choice"], "SY8089AAAC")      # USB 300 mA：线性稳压器发热超限
        self.assertEqual(choose_regulator(5, 3.3, 100, 4.4)["choice"], "XC6206P332MR")    # 小电流：基础库低压差稳压器
        self.assertEqual(choose_regulator(24, 5, 1000)["kind"], "buck")
        self.assertNotEqual(choose_regulator(5, 3.3, 500, 4.4)["choice"], "AMS1117-3.3")

    def test_buck_values(self):
        f = t_buck(copy.deepcopy(BASE), vin_net="VIN", vout_net="5V", vin=24, vout=5, current_ma=1000)
        notes = " ".join(f.notes)
        self.assertIn("TPS54202DDCR", notes)
        self.assertIn("选 22uH", notes)
        self.assertIn("Vout 5.0", notes)


class TemplateTest(unittest.TestCase):
    def test_full_node_spec(self):
        spec = build(("input-protect", {"vin_net": "VIN"}),
                     ("buck", {"vin_net": "VIN", "vout_net": "5V", "vin": 24, "vout": 5, "current_ma": 1000}),
                     ("buck", {"vin_net": "5V", "vout_net": "3V3", "vin": 5, "vout": 3.3, "current_ma": 500}),
                     ("usb-c-power", {"vout_net": "5V"}), ("rs485", {"ro": "U1.31", "di": "U1.30", "de": "U1.29"}),
                     ("opto-input", {"pin": "U1.25", "vin": 24}), ("i2c-sensor", {"scl": "U1.42", "sda": "U1.43"}),
                     ("relay", {"pin": "U1.26"}), ("led", {"pin": "U1.3"}), ("button", {"pin": "U1.11"}))
        ds = DesignSpec.from_dict(spec)
        self.assertFalse([i for i in lint(ds) if i["level"] == "error"])
        tree = power_tree(ds)
        self.assertEqual(tree["rails"]["VIN"]["source"], ["J1"])
        kinds = {g["out"]: g.get("kind") for g in tree["regulators"].values()}
        self.assertEqual(kinds.get("5V"), "buck")
        self.assertEqual(kinds.get("3V3"), "buck")
        refs = [p["ref"] for p in spec["parts"]]
        self.assertEqual(len(refs), len(set(refs)))  # 位号不重复


if __name__ == "__main__":
    unittest.main()
