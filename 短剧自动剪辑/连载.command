#!/bin/zsh
set -eu
cd "${0:A:h}"
exec python3 连载.py "${1:?请指定项目目录}" "${@:2}"
