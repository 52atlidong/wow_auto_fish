"""Run the packaged DSP and state machine without an audio device or a game."""
from pathlib import Path
import numpy as np
from fishing import Session, marker_state


def verify(samples_dir=None):
    keys = []
    def press(key):
        keys.append(key)
        return True

    session = Session(press, lambda message: None)
    now = 0.0

    def feed(state, signal):
        nonlocal now
        pcm = np.asarray(signal, dtype="<f4")
        for i in range(0, pcm.size, 960):
            chunk = pcm[i:i + 960]
            session.observe(state, now)
            session.audio(chunk, now)
            now += chunk.size / 48000

    def quiet(state, seconds):
        feed(state, np.zeros(round(seconds * 48000)))

    def expect(condition, message):
        if not condition:
            raise RuntimeError(f"回放测试失败：{message}")

    sounds = []
    t = np.arange(72000) / 48000
    for i, file_id in enumerate((569285, 568970, 569044)):
        if samples_dir:
            tone = np.fromfile(Path(samples_dir) / f"{file_id}.f32", dtype="<f4")
        else:
            envelope = (1 - np.exp(-35 * t)) * np.exp(-4 * t)
            tone = envelope * (np.sin(t * (430 + 280 * i) * 2 * np.pi) + 0.5 * np.sin(11000 * t**2))
        sounds.append(tone)
    quiet(None, 0.5)
    quiet(1, 0.5)
    expect(keys == [8], "校准键")
    for i, tone in enumerate(sounds):
        quiet(5 + i, 0.55)
        feed(5 + i, tone[:69600])
    quiet(1, 1)
    for i, tone in enumerate(sounds):
        expect(keys[-1] == 6, "抛竿")
        count = len(keys)
        quiet(2, 1.65)
        feed(2, 0.02 * np.sin(0.43 * np.arange(30000)))
        expect(len(keys) == count, "错误匹配其他声音")
        feed(2, 0.32 * tone + np.random.default_rng(i).uniform(-0.0005, 0.0005, len(tone)))
        feed(2, tone)
        expect(keys[count:] == [7], "咬钩或重复收竿")
        quiet(4, 0.4)
        quiet(3, 1.4)
        quiet(1, 1.5)
    expect(session.loot == 3, "拾取次数")
    count = len(keys)
    feed(None, sounds[0])
    expect(len(keys) == count, "失焦仍然发出按键")
    for state in range(1, 8):
        frame = np.zeros((24, 64, 4), dtype=np.uint8)
        for start, color in ((6, 5), (16, 6), (26, state)):
            frame[6:18, start:start + 10, :3] = [255 if color & mask else 0 for mask in (4, 2, 1)]
        expect(marker_state(frame) == state, "状态色标")
