#!/bin/sh
# Publish each sealed shard before proceeding to the next assigned shard.
set -eu
: "${PY:?Set PY to the pinned Mac study Python}"
gate=${1:?Specify the reviewed gate}
first=${2:?Specify the first shard}
last=${3:?Specify the last shard}
cd "$(dirname "$0")"
run_operator() {
    case "$gate" in
        gate1|gate2|gate3|gate4) "$PY" -B operator_gate.py "$gate" "$@" ;;
        debug-source-development-v1) "$PY" -B "$gate/operator_development.py" "$@" ;;
        debug-public-tests-development-v1) "$PY" -B "$gate/operator_public_tests.py" "$@" ;;
        debug-spec-clarity-development-v1) "$PY" -B "$gate/operator_spec_clarity.py" "$@" ;;
        verify-fields-development-v1) "$PY" -B "$gate/operator_verify.py" "$@" ;;
        verify-contract-development-v1) "$PY" -B "$gate/operator_contract.py" "$@" ;;
        gate2-v2|gate4-v2) "$PY" -B gate2-v2/operator_repair.py "$gate" "$@" ;;
        gate2-v3|gate4-v3) "$PY" -B gate2-v3/operator_public_repair.py "$gate" "$@" ;;
        gate2-v4|gate4-v4) "$PY" -B gate2-v4/operator_spec_repair.py "$gate" "$@" ;;
        gate2-v5) "$PY" -B "$gate/operator_verify_repair.py" "$@" ;;
        gate2-v6) "$PY" -B "$gate/operator_contract_repair.py" "$@" ;;
        gate4-four-family-v1) "$PY" -B "$gate/operator_four_family.py" "$@" ;;
        *) echo "Unknown stage: $gate" >&2; return 2 ;;
    esac
}
branch=codex/mac-five-gate-qualification
test "$(git branch --show-current)" = "$branch"
run_operator preflight
test "$first" -ge 1 && test "$last" -ge "$first"
i=$first
while test "$i" -le "$last"; do
    number=$(printf '%03d' "$i")
    folder="$gate/evidence/shard-$number"
    archive="$gate/packed/shard-$number-server.log.gz"
    if test -e "$folder"; then
        test -f "$folder/seal.json" || { echo "Unsealed shard requires inventory review: $folder" >&2; exit 1; }
    else
        run_operator collect "$i" || {
            echo "Acquisition stopped. Review and publish the retained incident before proceeding." >&2
            exit 1
        }
    fi
    test ! -e "$folder/interruption.json" || { echo "Interrupted shard requires review: $folder" >&2; exit 1; }
    run_operator archive "$i"
    test -f "$archive"
    git add -- "$folder" "$archive"
    if ! git diff --quiet --cached -- "$folder" "$archive"; then
        git -c commit.verbose=false commit --quiet --only -m "Seal $gate Mac first attempts in shard $number" -- "$folder" "$archive"
    fi
    git push origin "$branch"
    echo "Published $gate shard $number at $(git rev-parse --short HEAD)"
    i=$((i + 1))
done
