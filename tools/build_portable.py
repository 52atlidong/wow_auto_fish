"""Build self-contained archives. Only packagers need network access or developer tools."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".build/vendor"
STAGE = ROOT / ".build/portable"
DIST = ROOT / "dist"
LOCK = json.loads((ROOT / "tools/runtime-lock.json").read_text())


def asset(name):
    url, expected = LOCK[name]
    path = CACHE / name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError(f"SHA-256 mismatch: {name}")
        path.write_bytes(data)
    return path


def build(target):
    mac = target == "macos"
    if mac and (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise RuntimeError("macOS arm64 包需要在 Apple Silicon 上用 Xcode 命令行工具构建。")
    name = "AutoFishing-macOS-arm64" if mac else "AutoFishing-Windows-x64"
    with tempfile.TemporaryDirectory(dir=STAGE) as temp:
        root = Path(temp) / name
        app, runtime = root / "app", root / "runtime"
        app.mkdir(parents=True)
        for script in ["client.py", "fishing.py", "replay.py"] + ([] if mac else ["windows_client.py"]):
            shutil.copy2(ROOT / "portable" / script, app)
        shutil.copytree(ROOT / "AutoFishing", root / "AutoFishing")
        for readme in ("README.md", "README.zh-CN.md"):
            shutil.copy2(ROOT / readme, root)
        if mac:
            archive = asset(next(n for n in LOCK if n.endswith(".tar.gz")))
            subprocess.run(["tar", "-xzf", archive, "-C", root], check=True)
            (root / "python").rename(runtime)
            site = runtime / "lib/python3.13/site-packages"
            launcher = "Start.command"
            shutil.copy2(ROOT / "portable" / launcher, root)
            shutil.copy2(ROOT / "Stop.command", root)
            (root / "bin").mkdir()
            subprocess.run(["xcrun", "swiftc", "-O", "-target", "arm64-apple-macos14.0",
                            ROOT / "mac/Marker.swift", ROOT / "mac/main.swift", "-o", root / "bin/capture"], check=True)
        else:
            with zipfile.ZipFile(asset(next(n for n in LOCK if n.endswith("embed-amd64.zip")))) as z:
                z.extractall(runtime)
            site = runtime / "Lib/site-packages"
            (runtime / "python313._pth").write_bytes(b"python313.zip\r\n.\r\nLib/site-packages\r\n../app\r\n")
            for script in ("Start.cmd", "Stop.cmd"):
                contents = (ROOT / "portable" / script).read_text()
                (root / script).write_bytes(contents.replace("\n", "\r\n").encode())
            shutil.copy2(asset("cspa-license.txt"), root / "LICENSE-audio.txt")
        site.mkdir(parents=True, exist_ok=True)
        for filename in LOCK:
            if not filename.endswith(".whl") or mac != ("macosx" in filename):
                continue
            with zipfile.ZipFile(asset(filename)) as z:
                z.extractall(site)
        artifact = Path(temp) / (name + ".zip")
        if mac:
            subprocess.run([root / launcher, "--self-test"], check=True)
            subprocess.run(["/usr/bin/ditto", "-c", "-k", "--keepParent", root, artifact], check=True)
        else:
            with zipfile.ZipFile(artifact, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        z.write(f, f.relative_to(root.parent))
        with zipfile.ZipFile(artifact) as z:
            if z.testzip() is not None:
                raise RuntimeError("压缩包校验失败。")
        artifact.replace(DIST / artifact.name)
        staged = STAGE / name
        if staged.exists():
            shutil.rmtree(staged)
        root.rename(staged)
        print(DIST / artifact.name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("targets", nargs="+", choices=["windows", "macos"])
    args = parser.parse_args()
    for directory in CACHE, STAGE, DIST:
        directory.mkdir(parents=True, exist_ok=True)
    for target in args.targets:
        build(target)
