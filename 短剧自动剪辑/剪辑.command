#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="$PWD/.bin:$PATH"
py="python3"
ep="${1:?请指定集目录}"
root="${ep:h:h}"
for stage in check render verify; do
 "$py" skills/short-drama-edit/scripts/edit_tool.py "$stage" "$ep" --project-root "$root"
done
