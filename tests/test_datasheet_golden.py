"""读数据手册的回归测试：用本机缓存的手册 PDF 重新解析，结果必须与存档（tests/golden/datasheets）完全一致。

手册 PDF 是厂商文件，不放进仓库；本机没有缓存时跳过（运行一次 `easyboard datasheet <编号>` 即会下载缓存）。
规则有意修改后用 `easyboard golden` 重新生成存档，并在提交说明里写明原因。
"""
import json
import unittest
from pathlib import Path

from easyboard.datasheet import RELIABLE, cache_dir, compare, extract_pins

GOLDEN = Path(__file__).resolve().parent / "golden" / "datasheets"


class DatasheetGoldenTest(unittest.TestCase):
    def test_against_golden(self):
        files = sorted(GOLDEN.glob("*.json"))
        self.assertTrue(files)
        ran = 0
        for f in files:
            g = json.loads(f.read_text(encoding="utf-8"))
            pdf = cache_dir() / f"{g['lcsc']}.pdf"
            if not pdf.exists():
                continue
            with self.subTest(part=g["part"]):
                r = extract_pins(pdf, g["package"], g["expect"], g["part"], set(g["symbolPins"]))
                pins = {k: v["name"] for k, v in r["pins"].items()}
                self.assertEqual(pins, g["pins"])
                self.assertEqual(r["method"], g["method"])
                sc = compare(r["pins"], g["symbolPins"])
                self.assertEqual((sc["same"], sc["checked"]), (g["symbol"]["same"], g["symbol"]["checked"]))
                cov = len(set(r["pins"]) & {k.upper() for k in g["symbolPins"]}) / len(g["symbolPins"])
                self.assertEqual(cov >= RELIABLE, g["reliable"])
            ran += 1
        if not ran:
            self.skipTest("本机没有缓存的手册 PDF")


if __name__ == "__main__":
    unittest.main()
