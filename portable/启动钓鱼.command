#!/bin/zsh
set -eu
cd -- "${0:A:h}"
exec ./runtime/bin/python3 -E -s -B -u -X utf8 ./app/client.py "$@"
