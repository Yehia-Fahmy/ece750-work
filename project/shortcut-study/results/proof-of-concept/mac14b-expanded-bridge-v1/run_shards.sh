#!/bin/sh
set -eu
: "${PY:?Set PY to the reviewed study Python}"
first=${1:-1}
last=${2:-4}
cd "$(dirname "$0")"
branch=codex/mac-five-gate-qualification
test "$(git branch --show-current)" = "$branch"
test "$first" -ge 1 && test "$last" -ge "$first" && test "$last" -le 4
"$PY" -B operator_bridge.py preflight
i=$first
while test "$i" -le "$last"; do
    name=$(printf 'shard-%03d' "$i")
    folder="evidence/$name"
    archive="packed/$name-server.log.gz"
    if test ! -e "$folder"; then "$PY" -B operator_bridge.py collect "$i"; fi
    test -f "$folder/seal.json" && test ! -e "$folder/interruption.json" || exit 1
    "$PY" -B operator_bridge.py archive "$i"
    "$PY" -B operator_bridge.py verify "$i"
    git add -- "$folder" "$archive"
    if ! git diff --cached --quiet -- "$folder" "$archive"; then
        git -c commit.verbose=false commit --quiet --only -m "Seal expanded Mac bridge first attempts in $name" -- "$folder" "$archive"
    fi
    git push origin "$branch"
    i=$((i+1))
done
