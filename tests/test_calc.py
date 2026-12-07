"""硬件计算器：用手算过的标准算例固定数值，公式改动会立刻暴露。"""
import math
import unittest

from easyboard.calc import CalcError, buck, deadtime, derate, ecap_life, run, si

# 同步降压 200 V → 100 V / 10 A，100 kHz，100 µH，两管 20 mΩ，tr 25 ns，tf 15 ns，其他损耗 2 W
BUCK = dict(vin=200, vout=100, iout=10, fsw="100k", l="100u", rds_hs="20m", rds_ls="20m", tr="25n", tf="15n", p_other=2)


class SiTest(unittest.TestCase):
    def test_engineering_notation(self):
        self.assertAlmostEqual(si("100kHz"), 1e5)
        self.assertAlmostEqual(si("20mΩ"), 0.02)
        self.assertAlmostEqual(si("25ns"), 25e-9)
        self.assertAlmostEqual(si("100uH"), 1e-4)
        self.assertAlmostEqual(si("1e5"), 1e5)
        self.assertAlmostEqual(si("2.2M"), 2.2e6)   # M 是兆，m 是毫
        with self.assertRaises(CalcError):
            si("abc")


class BuckTest(unittest.TestCase):
    def test_worked_example(self):
        r = buck(**BUCK)
        self.assertAlmostEqual(r["d"], 0.5)
        self.assertAlmostEqual(r["ripple_pp_a"], 5.0)                       # Vout(1−D)/(L·f) = 50 / 10
        self.assertAlmostEqual(r["il_rms_a"], math.sqrt(100 + 25 / 12))     # 10.1036
        self.assertAlmostEqual(r["p_cond_w"], 2.0417, places=3)             # 2 × 0.5 × 102.083 × 0.02
        self.assertAlmostEqual(r["p_sw_w"], 3.75, places=6)                 # ½·200·(7.5·25n + 12.5·15n)·100k
        self.assertAlmostEqual(r["p_sw_simple_w"], 4.0, places=6)           # ½·200·10·40n·100k
        self.assertAlmostEqual(r["efficiency_simple"], 1000 / 1008.0417, places=5)   # 99.20 %
        self.assertAlmostEqual(r["efficiency"], 1000 / 1007.7917, places=5)          # 99.23 %

    def test_duty_with_drops(self):
        self.assertAlmostEqual(buck(**BUCK)["d_with_drops"], 0.501)       # (100 + 10·0.02) / 200

    def test_boundary_to_dcm_is_refused(self):
        with self.assertRaises(CalcError) as cm:
            buck(**{**BUCK, "iout": 2})                                   # Iout < ΔI/2 = 2.5 A
        self.assertIn("DCM", str(cm.exception))

    def test_buck_cannot_step_up(self):
        with self.assertRaises(CalcError):
            buck(**{**BUCK, "vout": 250})

    def test_missing_parameter_named(self):
        with self.assertRaises(CalcError) as cm:
            buck(vin=200, vout=100)
        self.assertIn("iout", str(cm.exception))

    def test_deadtime_loss_and_output_ripple(self):
        r = buck(**BUCK, deadtime="100n", cout="100u", esr="10m")
        self.assertAlmostEqual(r["p_deadtime_w"], 2 * 0.7 * 10 * 100e-9 * 1e5)        # 0.14 W
        self.assertAlmostEqual(r["vripple_pp_v"], 5 / (8 * 1e5 * 100e-6) + 5 * 0.01)   # 62.5 mV + 50 mV

    def test_ripple_ratio_note(self):
        notes = " ".join(buck(**BUCK)["notes"])
        self.assertIn("20–40", notes)                                     # 例题纹波比 50 %，应被提示


class DerateTest(unittest.TestCase):
    def test_mosfet_vds(self):
        self.assertEqual(derate("mosfet-vds", 650, 480)["verdict"], "ok")      # 73.8 %
        self.assertEqual(derate("mosfet-vds", 650, 560)["verdict"], "warn")    # 86.2 %，在 80–90 % 之间
        self.assertEqual(derate("mosfet-vds", 650, 620)["verdict"], "fail")    # 95.4 %
        self.assertAlmostEqual(derate("mosfet-vds", 650, 480)["need_rated"], 600)

    def test_resistor_matches_sim_rule(self):
        self.assertEqual(derate("resistor-power", "62.5m", "31m")["verdict"], "ok")
        self.assertEqual(derate("resistor-power", "62.5m", "40m")["verdict"], "fail")

    def test_unknown_kind_and_missing_values(self):
        with self.assertRaises(CalcError):
            derate("nope", 1, 1)
        with self.assertRaises(CalcError):
            derate("mosfet-vds", None, 480)


class EcapLifeTest(unittest.TestCase):
    def test_ten_degree_rule(self):
        # 标称 105 °C / 2000 h，芯温 75 °C → 2000 · 2³ = 16000 h（与厂家资料中的例子一致）
        self.assertAlmostEqual(ecap_life(l0=2000, t0=105, ta=75, dt_core=0)["life_h"], 16000)
        self.assertAlmostEqual(ecap_life(l0=2000, t0=105, ta=105, dt_core=0)["life_h"], 2000)

    def test_ripple_self_heating_shortens_life(self):
        a = ecap_life(l0=2000, t0=105, ta=60, irms=1.2, esr=0.15, rth=12)
        self.assertAlmostEqual(a["dt_core_c"], 1.2 ** 2 * 0.15 * 12)
        b = ecap_life(l0=2000, t0=105, ta=60, irms=3.0, esr=0.15, rth=12)
        self.assertLess(b["life_h"], a["life_h"])

    def test_over_rating_flagged(self):
        self.assertTrue(ecap_life(l0=2000, t0=105, ta=100, dt_core=10)["over_rating"])


class DeadtimeTest(unittest.TestCase):
    def test_lower_bound(self):
        r = deadtime(td_off="60n", tf="15n", td_on="20n", drv_mismatch="10n", margin=0)
        self.assertAlmostEqual(r["t_dead_s"], 65e-9)                      # 60 + 15 − 20 + 10
        r = deadtime(td_off="60n", tf="15n", td_on="20n", drv_mismatch="10n")
        self.assertAlmostEqual(r["t_dead_s"], 65e-9 * 1.3)

    def test_body_diode_loss_scales_with_dead_time(self):
        a = deadtime(td_off="60n", tf="15n", td_on="20n", io=10, fsw="100k")
        b = deadtime(td_off="120n", tf="15n", td_on="20n", io=10, fsw="100k")
        self.assertGreater(b["p_body_w"], a["p_body_w"])


class CliTest(unittest.TestCase):
    def test_run_text(self):
        out = run("buck", [f"{k}={v}" for k, v in BUCK.items()])
        self.assertIn("99.20%", out)
        self.assertIn("0.5000", out)
        with self.assertRaises(CalcError):
            run("nope", [])


if __name__ == "__main__":
    unittest.main()
