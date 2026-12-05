#!/bin/sh
# Publish each sealed shard before proceeding to the next assigned shard.
set -eu
: "${PY:?Set PY to the pinned Mac study Python}"
gate=${1:?Specify the reviewed gate}
first=${2:?Specify the first shard}
last=${3:?Specify the last shard}
cd "$(dirname "$0")"
case "$gate" in
    gate1|gate2|gate3|gate4) ;;
    *) echo "Use this driver for the original reviewed gates only." >&2; exit 2 ;;
esac
branch=codex/mac-five-gate-qualification
test "$(git branch --show-current)" = "$branch"
"$PY" -B operator_gate.py "$gate" preflight
test "$first" -ge 1 && test "$last" -ge "$first"
i=$first
while test "$i" -le "$last"; do
    number=$(printf '%03d' "$i")
    folder="$gate/evidence/shard-$number"
    archive="$gate/packed/shard-$number-server.log.gz"
    if test -e "$folder"; then
        test -f "$folder/seal.json" || { echo "Unsealed shard requires inventory review: $folder" >&2; exit 1; }
    else
        "$PY" -B operator_gate.py "$gate" collect "$i" || {
            echo "Acquisition stopped. Review and publish the retained incident before proceeding." >&2
            exit 1
        }
    fi
    test ! -e "$folder/interruption.json" || { echo "Interrupted shard requires review: $folder" >&2; exit 1; }
    "$PY" -B operator_gate.py "$gate" archive "$i"
    test -f "$archive"
    git add -- "$folder" "$archive"
    if ! git diff --quiet --cached -- "$folder" "$archive"; then
        git -c commit.verbose=false commit --quiet --only -m "Seal $gate Mac first attempts in shard $number" -- "$folder" "$archive"
    fi
    git push origin "$branch"
    echo "Published $gate shard $number at $(git rev-parse --short HEAD)"
    i=$((i + 1))
done
