import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "portable"))


@unittest.skipUnless(sys.platform == "win32", "Windows playback capture")
class WindowsAudioTests(unittest.TestCase):
    def test_windows_10_start_reaches_capture(self):
        import windows_client as client

        install = Mock()
        with patch.object(sys, "getwindowsversion", return_value=SimpleNamespace(build=19045)), \
             patch.object(client, "get_game", return_value=(100, 123, Path("retail"))), \
             patch.object(client, "singleton", return_value=nullcontext(7)), \
             patch.object(client, "wait", return_value=client.WAIT_TIMEOUT), \
             patch.object(client, "run_capture") as capture:
            client.run(install)
        install.assert_called_once_with(Path("retail"))
        capture.assert_called_once_with(100, 123, 7, 19045)

    def test_windows_build_selects_game_or_default_output(self):
        import capture_system_or_process_audio as audio
        from windows_client import open_audio

        for build, target in [(19041, audio.default_output()), (19045, audio.default_output()),
                              (20348, audio.process(123, scope="tree")), (22631, audio.process(123, scope="tree"))]:
            stream = Mock()
            block = Mock()
            block.to_bytes.return_value = b"pcm"
            stream.read.return_value = SimpleNamespace(blocks=[block], failure=None, reason=SimpleNamespace(value="data"))
            with self.subTest(build=build), patch.object(audio, "capture", return_value=nullcontext(stream)) as capture:
                with open_audio(123, build) as read:
                    self.assertEqual(read(), (b"pcm",))
                self.assertEqual(capture.call_args.args[0], target)

    def test_older_windows_uses_only_the_default_speaker_and_downmixes_stereo(self):
        import numpy as np
        import soundcard
        from windows_client import open_audio

        mic = Mock(isloopback=False, id="default")
        other_output = Mock(isloopback=True, id="other")
        output = Mock(isloopback=True, id="default")
        recorder = Mock()
        recorder.record.return_value = np.tile(np.array([0.25, 0.75], dtype="float32"), (960, 1))
        output.recorder.return_value = nullcontext(recorder)
        with patch.object(soundcard, "default_speaker", return_value=output), \
             patch.object(soundcard, "all_microphones", return_value=[mic, other_output, output]):
            with open_audio(123, 17763) as read:
                pcm, = read()
                np.testing.assert_array_equal(np.frombuffer(pcm, dtype="<f4"), np.full(960, 0.5))
            output.recorder.assert_called_once_with(samplerate=48000, channels=2)
            mic.recorder.assert_not_called()
            other_output.recorder.assert_not_called()


if __name__ == "__main__":
    unittest.main()
