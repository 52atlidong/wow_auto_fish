import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import time

from mss import MSS
import numpy as np

from fishing import Session, marker_state

user = C.WinDLL("user32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)
callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


def api(library, name, result, *args):
    fn = getattr(library, name)
    fn.argtypes, fn.restype = args, result
    return fn


enum_windows = api(user, "EnumWindows", W.BOOL, callback, W.LPARAM)
is_visible = api(user, "IsWindowVisible", W.BOOL, W.HWND)
foreground = api(user, "GetForegroundWindow", W.HWND)
window_pid = api(user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
get_rect = api(user, "GetClientRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
to_screen = api(user, "ClientToScreen", W.BOOL, W.HWND, C.POINTER(W.POINT))
open_process = api(kernel, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
query_path = api(kernel, "QueryFullProcessImageNameW", W.BOOL, W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD))
close = api(kernel, "CloseHandle", W.BOOL, W.HANDLE)
mutex = api(kernel, "CreateMutexW", W.HANDLE, W.LPVOID, W.BOOL, W.LPCWSTR)
open_mutex = api(kernel, "OpenMutexW", W.HANDLE, W.DWORD, W.BOOL, W.LPCWSTR)
release_mutex = api(kernel, "ReleaseMutex", W.BOOL, W.HANDLE)
create_event = api(kernel, "CreateEventW", W.HANDLE, W.LPVOID, W.BOOL, W.BOOL, W.LPCWSTR)
open_event = api(kernel, "OpenEventW", W.HANDLE, W.DWORD, W.BOOL, W.LPCWSTR)
set_event = api(kernel, "SetEvent", W.BOOL, W.HANDLE)
wait = api(kernel, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
OWNER_NAME = r"Local\WoWAutoFishingHelper"
STOP_NAME = OWNER_NAME + ".Stop"
WAIT_TIMEOUT = 258


class Keyboard(C.Structure):
    _fields_ = [("vk", W.WORD), ("scan", W.WORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


class Mouse(C.Structure):
    _fields_ = [("x", W.LONG), ("y", W.LONG), ("data", W.DWORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


class InputData(C.Union):
    _fields_ = [("keyboard", Keyboard), ("mouse", Mouse)]


class Input(C.Structure):
    _fields_ = [("type", W.DWORD), ("data", InputData)]


send_input = api(user, "SendInput", W.UINT, W.UINT, C.POINTER(Input), C.c_int)
map_key = api(user, "MapVirtualKeyW", W.UINT, W.UINT, W.UINT)


def process_id(hwnd):
    pid = W.DWORD()
    window_pid(hwnd, C.byref(pid))
    return pid.value


def get_game():
    matches = []
    selected = os.environ.get("WOW_RETAIL")

    @callback
    def collect(hwnd, _):
        if not is_visible(hwnd):
            return True
        pid = process_id(hwnd)
        process = open_process(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not process:
            return True
        try:
            name = C.create_unicode_buffer(32768)
            size = W.DWORD(len(name))
            if query_path(process, 0, name, C.byref(size)):
                path = Path(name.value)
                if path.name.lower() == "wow.exe" and path.parent.name.lower() == "_retail_":
                    if not selected or Path(selected).resolve() == path.parent.resolve():
                        rect = W.RECT()
                        if get_rect(hwnd, C.byref(rect)) and rect.right >= 320:
                            matches.append((rect.right * rect.bottom, hwnd, pid, path.parent))
        finally:
            close(process)
        return True

    if not enum_windows(collect, 0):
        raise C.WinError(C.get_last_error())
    if not matches:
        raise RuntimeError("请先登录 Windows 正式服，并让游戏窗口可见。也请核对 WOW_RETAIL（如已设置）。")
    if len({entry[2] for entry in matches}) > 1:
        active = [entry for entry in matches if entry[1] == foreground()]
        if not active:
            raise RuntimeError("发现多个游戏进程，请将目标游戏置于前台，或用 WOW_RETAIL 指定安装目录。")
        matches = active
    return max(matches)[1:]


def press(hwnd, pid, key):
    if foreground() != hwnd or process_id(hwnd) != pid:
        return False
    scan = map_key(0x6F + key, 0)  # VK_F1 is 0x70
    event = Input(type=1)
    event.data.keyboard = Keyboard(0, scan, 8, 0, 0)  # KEYEVENTF_SCANCODE
    if send_input(1, C.byref(event), C.sizeof(event)) != 1:
        raise RuntimeError("Windows 拒绝发送按键。请让游戏与助手均以普通用户身份运行。")
    try:
        time.sleep(0.045)
    finally:
        event.data.keyboard.flags |= 2  # KEYEVENTF_KEYUP
        if send_input(1, C.byref(event), C.sizeof(event)) != 1:
            raise RuntimeError("Windows 未能释放功能键，请检查游戏与助手权限。")
    return True


def read_marker(camera, hwnd):
    if foreground() != hwnd:
        return None
    rect, origin = W.RECT(), W.POINT()
    if not get_rect(hwnd, C.byref(rect)) or not to_screen(hwnd, C.byref(origin)):
        return None
    # Lua anchors the tiles at (32, 48) UI units inside the top-left client area.
    width, height = min(rect.right, max(400, rect.right // 4)), min(rect.bottom, max(220, rect.bottom // 5))
    if width < 12 or height < 6:
        return None
    shot = camera.grab((origin.x, origin.y, origin.x + width, origin.y + height))
    return marker_state(np.asarray(shot)) if foreground() == hwnd else None


@contextmanager
def singleton():
    handle = mutex(None, True, OWNER_NAME)
    if not handle:
        raise C.WinError(C.get_last_error())
    try:
        if C.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            raise RuntimeError("已有助手运行。")
        try:
            request = create_event(None, True, False, STOP_NAME)
            if not request:
                raise C.WinError(C.get_last_error())
            try:
                yield request
            finally:
                close(request)
        finally:
            release_mutex(handle)
    finally:
        close(handle)


def stop():
    # Open existing objects only. The command is usable with the game closed.
    for _ in range(20):
        owner = open_mutex(0x100001, False, OWNER_NAME)  # SYNCHRONIZE | MUTEX_MODIFY_STATE
        if not owner:
            if C.get_last_error() == 2:  # ERROR_FILE_NOT_FOUND
                return False
            raise C.WinError(C.get_last_error())
        request = open_event(2, False, STOP_NAME)  # EVENT_MODIFY_STATE
        if request:
            break
        error = C.get_last_error()
        close(owner)
        if error != 2:
            raise C.WinError(error)
        time.sleep(0.05)
    else:
        raise RuntimeError("未找到助手的退出通道。旧版 Windows 助手可在原窗口按 Ctrl+C 退出。")
    try:
        try:
            if not set_event(request):
                raise C.WinError(C.get_last_error())
        finally:
            close(request)
        result = wait(owner, 5000)
        if result == WAIT_TIMEOUT:
            raise RuntimeError("已请求关闭，助手尚未完成退出。")
        if result not in (0, 128):  # WAIT_OBJECT_0, WAIT_ABANDONED
            raise C.WinError(C.get_last_error())
        release_mutex(owner)
        return True
    finally:
        close(owner)


def run(install, check=False):
    build = sys.getwindowsversion().build
    if build >= 15063:
        api(user, "SetProcessDpiAwarenessContext", W.BOOL, W.HANDLE)(-4)
    else:
        api(C.WinDLL("shcore"), "SetProcessDpiAwareness", C.c_long, C.c_int)(2)
    hwnd, pid, retail = get_game()
    if build >= 20348:
        print(f"Windows 内部版本 {build}，仅采集魔兽进程音频。", flush=True)
    else:
        print(f"Windows 内部版本 {build}，使用兼容模式，采集默认播放设备的声音。"
              "请让魔兽使用该设备，并暂停同一设备上的音乐或视频。", flush=True)
    if check:
        print(f"找到游戏 PID {pid}，安装目录 {retail}。")
        with open_audio(pid, build):
            print("音频设备已就绪。")
        return
    with singleton() as request:
        install(retail)
        if wait(request, 0) == WAIT_TIMEOUT:
            run_capture(hwnd, pid, request, build)


@contextmanager
def open_audio(pid, build):
    # The bundled capture library requires build 19041 even for endpoint loopback.
    if build < 19041:
        import soundcard

        speaker_id = soundcard.default_speaker().id
        loopback = next((device for device in soundcard.all_microphones(include_loopback=True)
                         if device.isloopback and device.id == speaker_id), None)
        if loopback is None:
            raise RuntimeError("找不到默认播放设备，请在 Windows 声音设置中选择可播放魔兽声音的设备。")
        with loopback.recorder(samplerate=48000, channels=2) as recorder:
            def read():
                samples = recorder.record(numframes=960)
                return (samples.mean(axis=1).tobytes(),)

            yield read
        return

    import capture_system_or_process_audio as audio

    target = audio.process(pid, scope="tree") if build >= 20348 else audio.default_output()
    converter = audio.OutputConverter(rate=48000, channels=1, sample_format="f32")
    with audio.capture(target, output_converter=converter, silence_on_idle=True) as stream:
        def read():
            outcome = stream.read(frames=960, timeout_ms=40)
            if outcome.failure is not None:
                raise RuntimeError(f"音频采集中断：{outcome.failure}")
            if outcome.reason.value == "eof":
                return None
            return tuple(block.to_bytes() for block in outcome.blocks)

        yield read


def run_capture(hwnd, pid, request, build):
    session = Session(lambda key: wait(request, 0) == WAIT_TIMEOUT and press(hwnd, pid, key))
    next_video = 0
    with MSS() as camera, open_audio(pid, build) as read_audio:
        print("已连接魔兽。请切回游戏，在水边输入 /afish 开始或停止。", flush=True)
        while wait(request, 0) == WAIT_TIMEOUT and process_id(hwnd) == pid:
            now = time.monotonic()
            if now >= next_video:
                state = read_marker(camera, hwnd)
                session.observe(state, now)
                next_video = now + 1 / 12
            blocks = read_audio()
            if blocks is None:
                break
            for block in blocks:
                session.audio(block, time.monotonic())
