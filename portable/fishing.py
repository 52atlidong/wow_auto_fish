"""Shared fishing session. Backends provide marker states, 48 kHz mono PCM and key presses."""
from collections import deque

import numpy as np

READY, CHANNEL, LOOT, WAIT = range(1, 5)
SAMPLES = (5, 6, 7)
FFT_SIZE, HOP, LENGTH = 1024, 256, 60
EDGES = np.array([2, 4, 6, 9, 13, 18, 25, 34, 47, 65, 89, 122, 168, 231, 320])
WINDOW = np.hanning(FFT_SIZE + 1)[:-1].astype(np.float32)


def features(block):
    transform = np.fft.rfft(block * WINDOW)
    power = transform.real**2 + transform.imag**2
    return np.sqrt(np.add.reduceat(power[:EDGES[-1]], EDGES[:-1]) / np.diff(EDGES))


def signature(frames):
    values = np.asarray(frames)
    changes = values - values.mean(axis=0)
    norm, change_norm = np.linalg.norm(values), np.linalg.norm(changes)
    if min(norm, change_norm) < 0.0001:
        return None
    return values.ravel() / norm, changes.ravel() / change_norm


def reference(frames):
    if len(frames) >= LENGTH:
        powers = np.einsum("ij,ij->i", frames, frames)
        peak = int(powers.argmax())
        if powers[peak] > max(0.00001, 4 * np.quantile(powers, 0.2)):
            start = min(max(peak - 16, 0), len(frames) - LENGTH)
            result = signature(frames[start:start + LENGTH])
            if result is not None:
                return result
    raise RuntimeError("校准失败：未收到清晰的鱼漂声。请检查游戏音效，并在安静的水域重新启动助手。")


class Session:
    def __init__(self, press, log=print):
        self.press, self.log = press, log
        self.state = None
        self.since = self.last_frame = self.last_key = -float("inf")
        self.templates = {}
        self.recording = []
        self.recent = deque(maxlen=LENGTH)
        self.pending = np.empty(0, dtype=np.float32)
        self.reeled = self.counted_loot = False
        self.attempts = self.loot = 0

    def reset_audio(self):
        self.recording.clear()
        self.recent.clear()
        self.pending = np.empty(0, dtype=np.float32)

    def observe(self, value, now):
        if now - self.last_frame > 1:
            self.state = None
            self.reset_audio()
        self.last_frame = now
        if value != self.state:
            if self.state in SAMPLES and value is not None:
                self.templates[self.state] = reference(self.recording)
            self.reset_audio()
            self.state, self.since, self.attempts = value, now, 0
            if value == READY:
                self.reeled = self.counted_loot = False
            elif value == CHANNEL:
                self.log("已确认抛竿，正在听咬钩声。")
            elif value == LOOT and not self.counted_loot:
                self.counted_loot = True
                self.loot += 1
                self.log(f"游戏已打开拾取，共 {self.loot} 次。")
            elif value == SAMPLES[0]:
                self.templates.clear()
                self.log("正在校准三种鱼漂音效，约 6 秒。")
            elif value is None:
                self.log("已暂停，等待游戏回到前台并显示钓鱼标记。")
        if value != READY or now - self.since < 0.3 or now - self.last_key < 3:
            return
        if self.attempts >= 3:
            raise RuntimeError("连续三次未响应。请检查钓鱼技能、水面位置、前台窗口及按键权限。")
        key = 6 if len(self.templates) == 3 else 8
        if self.press(key):
            self.last_key = now
            self.attempts += 1
            self.log("抛竿。" if key == 6 else "请求校准。")

    def audio(self, pcm, now):
        sampling = self.state in SAMPLES
        if now - self.last_frame >= 1 or not (sampling or (
            self.state == CHANNEL and not self.reeled and now - self.since >= 1.4 and len(self.templates) == 3
        )):
            return
        data = np.concatenate((self.pending, np.frombuffer(pcm, dtype="<f4")))
        offset = 0
        while offset + FFT_SIZE <= data.size:
            bands = features(data[offset:offset + FFT_SIZE])
            offset += HOP
            if sampling:
                if len(self.recording) < 500:
                    self.recording.append(bands)
            else:
                self.recent.append(bands)
                if len(self.recent) == LENGTH and self.match():
                    if self.press(7):
                        self.reeled, self.last_key = True, now
                        self.log("识别到咬钩，已发送收竿按键。")
                        break
        self.pending = data[offset:].copy() if not self.reeled else data[:0]

    def match(self):
        candidate = signature(self.recent)
        return candidate is not None and any(
            shape @ candidate[0] > 0.87 and changes @ candidate[1] > 0.60
            for shape, changes in self.templates.values()
        )


def marker_state(bgra):
    """Find magenta/cyan tiles on a sampled BGRA image from the visible game area."""
    b, g, r = bgra[::3, :, :3].transpose(2, 0, 1)
    magenta = (r > 155) & (b > 155) & (g < 75)
    rows, starts = np.where(magenta & ~np.pad(magenta[:, :-1], ((0, 0), (1, 0))))
    for y, start in zip(rows, starts):
        end = start + 1
        while end < magenta.shape[1] and magenta[y, end]:
            end += 1
        width = end - start
        second, third = end + width // 2, end + width + width // 2
        if width < 3 or third >= magenta.shape[1]:
            continue
        if r[y, second] < 75 and g[y, second] > 155 and b[y, second] > 155:
            bits = [channel[y, third] for channel in (r, g, b)]
            if all(v < 75 or v > 155 for v in bits):
                value = sum(1 << i for i, v in enumerate(bits) if v > 155)
                if value:
                    return value
    return None
