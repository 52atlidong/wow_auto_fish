"""Entry point for both portable distributions."""
import argparse
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent


def install_addon(retail):
    source = ROOT / "AutoFishing"
    addons = retail / "Interface" / "AddOns"
    if not addons.is_dir():
        raise RuntimeError(f"找不到正式服插件目录：{addons}")
    target = addons / source.name
    toc = target / "AutoFishing.toc"
    if target.exists() and (not toc.is_file() or "## SavedVariables: AutoFishingRestore" not in toc.read_text(encoding="utf-8-sig")):
        raise RuntimeError(f"已有其他同名插件，请检查 {target}")
    target.mkdir(exist_ok=True)
    changed = False
    for name in ("Locales.lua", "AutoFishing.lua", "AutoFishing.toc"):
        data = (source / name).read_bytes()
        dest = target / name
        if dest.is_file() and dest.read_bytes() == data:
            continue
        with tempfile.NamedTemporaryFile(dir=target, delete=False) as temp:
            staging = Path(temp.name)
            try:
                temp.write(data)
                temp.close()
                os.chmod(staging, 0o644)
                os.replace(staging, dest)
            finally:
                staging.unlink(missing_ok=True)
        changed = True
    if changed:
        print("插件已更新，请在游戏内输入 /reload。", flush=True)


def mac_retail():
    if os.environ.get("WOW_RETAIL"):
        return Path(os.environ["WOW_RETAIL"]).expanduser()
    bottles = Path.home() / "Library/Application Support/CrossOver/Bottles"
    paths = list(bottles.glob("*/drive_c/Program Files (x86)/World of Warcraft/_retail_"))
    if len(paths) != 1:
        raise RuntimeError("请设置 WOW_RETAIL 为目标客户端的 _retail_ 完整路径。")
    return paths[0]


def stop_mac():
    from contextlib import closing
    import select

    # Released Mac builds already hold this per-user lock for the bridge's lifetime.
    # Find the holder across installs, without signalling other copies of Python.
    lock = Path(tempfile.gettempdir()) / "AutoFishing.lock"
    if not lock.is_file():
        return False
    holders = subprocess.run(
        ["/usr/sbin/lsof", "-nP", "-t", "-a", "-u", str(os.getuid()), "-c", "capture", "--", lock],
        stdout=subprocess.PIPE, text=True,
    )
    if holders.returncode not in (0, 1):
        raise RuntimeError("无法查询钓鱼助手进程。")
    for item in holders.stdout.split():
        pid = int(item)
        command = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "command="],
                                 capture_output=True, text=True).stdout.strip()
        if not command.endswith("/bin/capture --bridge"):
            continue
        # Register before signalling so a fast exit cannot be missed.
        with closing(select.kqueue()) as queue:
            event = select.kevent(pid, filter=select.KQ_FILTER_PROC,
                                  flags=select.KQ_EV_ADD, fflags=select.KQ_NOTE_EXIT)
            try:
                queue.control([event], 0, 0)
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                return False
            if not queue.control(None, 1, 5):
                raise RuntimeError("助手尚未退出，请稍后再次检查。")
        return True
    return False


def run_mac(check):
    bridge = ROOT / "bin" / "capture"
    if check:
        return subprocess.run([bridge, "--check"]).returncode
    from fishing import Session
    install_addon(mac_retail())
    proc = subprocess.Popen([bridge, "--bridge"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def press(key):
        proc.stdin.write(bytes([key]))
        proc.stdin.flush()
        return True

    session = Session(press)
    try:
        while True:
            header = proc.stdout.read(5)
            if not header:
                return proc.wait()
            if len(header) != 5:
                raise RuntimeError("采集进程提前退出。")
            tag, length = struct.unpack("<BI", header)
            if length > 1024 * 1024:
                raise RuntimeError("采集包长度异常。")
            payload = proc.stdout.read(length)
            if len(payload) != length:
                raise RuntimeError("采集进程提前退出。")
            if tag == 1 and length == 1:
                session.observe(payload[0] or None, time.monotonic())
            elif tag == 2:
                session.audio(payload, time.monotonic())
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
        proc.stdout.close()
        proc.stdin.close()


def main():
    parser = argparse.ArgumentParser(description="魔兽世界自动钓鱼")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="检查窗口及运行条件")
    mode.add_argument("--self-test", action="store_true", help="离线回放测试，不向游戏发送按键")
    mode.add_argument("--stop", action="store_true", help="关闭当前用户的桌面助手")
    args = parser.parse_args()
    if sys.platform == "win32":
        import windows_client
    if args.stop:
        if sys.platform == "win32":
            stopped = windows_client.stop()
        elif sys.platform == "darwin":
            stopped = stop_mac()
        else:
            raise RuntimeError("当前系统不受支持。")
        print("钓鱼助手已关闭。" if stopped else "钓鱼助手未运行。")
        return 0
    if args.self_test:
        from replay import verify
        verify()
        print("通过内置回放测试。")
        return 0
    if sys.platform == "win32":
        windows_client.run(install_addon, args.check)
        return 0
    if sys.platform == "darwin":
        return run_mac(args.check)
    raise RuntimeError("当前系统不受支持。")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("助手已关闭。")
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"启动或运行失败：{error}")
