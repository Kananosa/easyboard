"""运行模式诊断：全离线回落、设置为全离线、在线、半离线；--fix 切到半离线（用假的 CLI，不改本机设置）。"""
import unittest
from unittest import mock

from easyboard.eda import diagnose


class FakeCli:
    def __init__(self, mode):
        self.mode, self.calls = mode, []

    def run(self, args, timeout_s=120):
        self.calls.append(args)
        if args[:2] == ["mode", "switch"]:
            self.mode = "HALF_OFFLINE"
            return {"changed": True}
        return {"mode": self.mode}


class ModeTest(unittest.TestCase):
    def test_half_offline_ok(self):
        ok, text = diagnose.check_mode(FakeCli("HALF_OFFLINE"))
        self.assertTrue(ok)

    def test_fallback_offline_reported_and_fixed(self):
        with mock.patch.object(diagnose, "configured_mode", return_value=("HALF_OFFLINE", 5000)):
            ok, text = diagnose.check_mode(FakeCli("OFFLINE"))
            self.assertFalse(ok)
            self.assertIn("回落", text)
            cli = FakeCli("OFFLINE")
            ok, text = diagnose.check_mode(cli, fix=True)
            self.assertTrue(ok)
            self.assertIn(["mode", "switch", "--target", "half_offline"], cli.calls)

    def test_online_not_switched(self):
        cli = FakeCli("ONLINE")
        ok, text = diagnose.check_mode(cli, fix=True)
        self.assertFalse(ok)
        self.assertFalse([c for c in cli.calls if c[:2] == ["mode", "switch"]])


if __name__ == "__main__":
    unittest.main()
