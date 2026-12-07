"""布线后过孔（地缝合、孤岛、散热）的单元测试。"""
import unittest

from easyboard.design.ground import _pt_seg
from easyboard.design.stitching import Copper, islands, parse_rings, plan_island_vias, plan_stitching

MM = 1 / 0.0254


def pad(num, x, y, net, w=20, h=20):
    return {"num": num, "x": x, "y": y, "w": w, "h": h, "rot": 0, "net": net}


BOARD = (400.0, 300.0)
POURS = [{"net": "GND", "layer": 1, "rect": [12, 12, 388, 288]}, {"net": "GND", "layer": 2, "rect": [12, 12, 388, 288]}]


class StitchTest(unittest.TestCase):
    def test_grid_avoids_copper_and_parts(self):
        pads = {"R1": {"pads": [pad("1", 100, 150, "SIG"), pad("2", 140, 150, "GND")]}}
        lines = [{"net": "SIG", "layer": 1, "x0": 100, "y0": 150, "x1": 300, "y1": 150, "width": 8}]
        out = plan_stitching(pads, BOARD, "GND", lines, [], POURS)
        self.assertTrue(out["stitch"])
        for v in out["stitch"]:
            self.assertGreaterEqual(_pt_seg((v["x"], v["y"]), (100, 150), (300, 150)), 0.3 * MM + 4 + 0.5 * MM - 1e-6)  # 半径 + 半线宽 + 0.5 mm
            self.assertTrue(0.8 * MM <= v["x"] <= BOARD[0] - 0.8 * MM)

    def test_no_top_ground_no_stitch(self):
        pours = [{"net": "3V3", "layer": 1, "rect": [12, 12, 388, 288]}, POURS[1]]
        out = plan_stitching({}, BOARD, "GND", [], [], pours)
        self.assertEqual(out["stitch"], [])
        self.assertIn("不打地缝合过孔", out["notes"][-1])

    def test_thermal_only_on_exposed_ground_pad(self):
        qfn = [pad(str(i), 100 + 20 * i, 100, "SIG", 10, 30) for i in range(1, 9)] + [pad("EP", 180, 160, "GND", 120, 120)]
        sot = [pad("1", 300, 100, "GND", 40, 90), pad("2", 330, 100, "3V3", 40, 90), pad("3", 360, 100, "5V", 40, 90),
               pad("4", 330, 200, "3V3", 140, 90)]
        out = plan_stitching({"U1": {"pads": qfn}, "U2": {"pads": sot}}, BOARD, "GND", [], [], POURS)
        self.assertTrue(out["thermal"])
        self.assertEqual({v["pad"] for v in out["thermal"]}, {"U1.EP"})
        self.assertTrue(any("U2.4" in n and "不打过孔" in n for n in out["notes"]))

    def test_parse_rings_and_islands(self):
        ring = [0, 0, "L", 10, 0, 10, 10, "ARC", 90, 0, 10, "L", 0, 0]
        rings = parse_rings([ring])
        self.assertEqual(rings[0][:3], [(0, 0), (100, 0), (100, 100)])
        fills = [rings, parse_rings([[20, 20, "L", 30, 20, 30, 30, 20, 30, 20, 20]])]
        self.assertEqual(islands(fills, [(50, 50)]), [1])
        made, failed = plan_island_vias(fills, [1], Copper({}, [], [], []), "GND")
        self.assertEqual(failed, [])
        self.assertTrue(200 < made[0]["x"] < 300 and 200 < made[0]["y"] < 300)


class PowerPourTest(unittest.TestCase):
    def test_theta_to_area(self):
        from easyboard.design.power import theta_to_area
        self.assertAlmostEqual(theta_to_area(135), 16)
        self.assertAlmostEqual(theta_to_area(107), 100)
        self.assertTrue(16 < theta_to_area(118) < 100)
        self.assertIsNone(theta_to_area(40))

    def test_stitch_skips_power_patch(self):
        pours = POURS + [{"net": "3V3", "layer": 1, "rect": [100, 100, 250, 200]}]
        out = plan_stitching({}, BOARD, "GND", [], [], pours)
        self.assertTrue(out["stitch"])
        self.assertFalse([v for v in out["stitch"] if 100 - 40 <= v["x"] <= 250 + 40 and 100 - 40 <= v["y"] <= 200 + 40])


if __name__ == "__main__":
    unittest.main()
