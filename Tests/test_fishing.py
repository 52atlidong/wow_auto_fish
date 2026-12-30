import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "portable"))
from client import install_addon
from fishing import CHANNEL, READY, SAMPLES, WAIT, Session
from replay import verify


class FishingTests(unittest.TestCase):
    def test_end_to_end_audio_replay(self):
        verify()

    def test_missing_cast_is_bounded(self):
        keys = []
        session = Session(lambda key: keys.append(key) is None, lambda text: None)
        with self.assertRaisesRegex(RuntimeError, "连续三次"):
            for tick in range(120):
                session.observe(1, tick * 0.1)
        self.assertEqual(keys, [8, 8, 8])

    def test_recasts_after_a_missed_bite_and_focus_change(self):
        keys = []

        def press(key):
            keys.append(key)
            return True

        session = Session(press, lambda text: None)
        session.templates = dict.fromkeys(SAMPLES)
        now = 0.0
        for state, ticks in [(READY, 10), (CHANNEL, 20), (None, 240), (WAIT, 10), (READY, 10)]:
            for _ in range(ticks):
                session.observe(state, now)
                now += 0.1
            if state is None:
                self.assertEqual(keys, [6])
        self.assertEqual(keys, [6, 6])

    def test_silent_calibration_is_rejected(self):
        session = Session(lambda _: True, lambda _: None)
        session.observe(5, 0)
        with self.assertRaisesRegex(RuntimeError, "校准失败"):
            session.observe(6, 0.5)

    def test_installer_upgrades_addon_with_locales(self):
        with TemporaryDirectory() as folder:
            retail = Path(folder)
            target = retail / "Interface/AddOns/AutoFishing"
            target.mkdir(parents=True)
            (target / "AutoFishing.toc").write_text("## SavedVariables: AutoFishingRestore\nAutoFishing.lua\n")
            (target / "AutoFishing.lua").write_text("-- old version")
            install_addon(retail)
            source = Path(__file__).resolve().parents[1] / "AutoFishing"
            for name in ("Locales.lua", "AutoFishing.lua", "AutoFishing.toc"):
                self.assertEqual((target / name).read_bytes(), (source / name).read_bytes())

    def test_installer_preserves_unrelated_addon(self):
        with TemporaryDirectory() as folder:
            retail = Path(folder)
            target = retail / "Interface/AddOns/AutoFishing"
            target.mkdir(parents=True)
            toc = target / "AutoFishing.toc"
            toc.write_text("another addon")
            with self.assertRaisesRegex(RuntimeError, "同名"):
                install_addon(retail)
            self.assertEqual(toc.read_text(), "another addon")


if __name__ == "__main__":
    unittest.main()
