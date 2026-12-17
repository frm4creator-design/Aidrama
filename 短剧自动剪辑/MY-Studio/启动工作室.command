#!/bin/zsh
set -eu
cd "$(dirname "$0")"
export PATH="$PWD/../.bin:$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin:$PATH"
url="http://127.0.0.1:8768"
if /usr/bin/curl --noproxy '*' -fs --max-time 2 "$url/" | /usr/bin/grep -q 'LAYAR · Malaysia Drama Studio'; then
  /usr/bin/open "$url"
else
  export LAYAR_PORT=8768
  exec python3 -B studio.py --open
fi
