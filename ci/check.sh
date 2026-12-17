#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s director
python3 -B director/editor.py director/example.json >/dev/null
python3 -B director/h3_local.py director/example.json A
python3 -B director/producer.py director/example.json
(
 cd 短剧自动剪辑/MY-Studio
 python3 -B demo_assets.py
 python3 -B -m unittest discover
)
