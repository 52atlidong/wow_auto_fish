#!/bin/zsh
set -eu
cd -- "${0:A:h}"
app=".build/portable/AutoFishing-macOS-arm64"
if [[ ! -x "$app/runtime/bin/python3" ]]; then
    if [[ -f dist/AutoFishing-macOS-arm64.zip ]]; then
        mkdir -p .build/portable
        ditto -x -k dist/AutoFishing-macOS-arm64.zip .build/portable
    else
        /usr/bin/python3 tools/build_portable.py macos
    fi
fi
exec "$app/启动钓鱼.command" "$@"
