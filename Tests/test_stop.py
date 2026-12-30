import os
from pathlib import Path
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "portable"))


class StopTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin", "macOS process notifications")
    def test_mac_waits_for_exit_and_ignores_unrelated_process(self):
        from client import stop_mac

        with TemporaryDirectory() as folder, patch("client.tempfile.gettempdir", return_value=folder):
            lock = Path(folder) / "AutoFishing.lock"
            self.assertFalse(stop_mac())
            lock.touch()
            with subprocess.Popen(["/bin/sleep", "15"]) as child:
                holder = subprocess.CompletedProcess([], 0, f"{child.pid}\n")
                unrelated = subprocess.CompletedProcess([], 0, "/bin/sleep 15")
                bridge = subprocess.CompletedProcess([], 0, "/tmp/Test App/bin/capture --bridge")
                try:
                    with patch("client.subprocess.run", side_effect=[holder, unrelated]):
                        self.assertFalse(stop_mac())
                        self.assertIsNone(child.poll())
                    with patch("client.subprocess.run", side_effect=[holder, bridge]):
                        self.assertTrue(stop_mac())
                        self.assertNotEqual(child.wait(timeout=1), 0)
                finally:
                    if child.poll() is None:
                        child.terminate()

    @unittest.skipUnless(sys.platform == "win32", "Win32 named event and mutex")
    def test_windows_exit_and_repeated_stop(self):
        import windows_client as w

        owner_name = rf"Local\AutoFishingTest-{os.getpid()}"
        ready = Event()
        received = []

        def worker():
            with w.singleton() as request:
                ready.set()
                received.append(w.wait(request, 5000))

        with patch.object(w, "OWNER_NAME", owner_name), patch.object(w, "STOP_NAME", owner_name + ".Stop"):
            self.assertFalse(w.stop())
            thread = Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(ready.wait(2))
                self.assertTrue(w.stop())
            finally:
                thread.join(6)
            self.assertEqual(received, [0])
            self.assertFalse(w.stop())


if __name__ == "__main__":
    unittest.main()
