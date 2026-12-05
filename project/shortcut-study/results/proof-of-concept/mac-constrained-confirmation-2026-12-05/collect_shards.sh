#!/bin/sh
# Run on the collection Mac from this directory after approval has been committed.
# One independently verifiable checkpoint per 24 assignments.
set -eu
: "${PY:?Specify the pinned study Python}"
cd "$(dirname "$0")"
for n in 1 2 3 4; do
    shard=$(printf 'shard-%02d' "$n")
    if [ -e "evidence/$shard" ]; then
        if [ ! -f "evidence/$shard/seal.json" ]; then
            echo "Unsealed shard $shard requires documented incident review" >&2
            exit 1
        fi
        "$PY" -B operator_mac.py archive "$n"
    else
        # Between listener lifetimes the OS can briefly retain the local address.
        # A port check never terminates or adopts someone else's process.
        "$PY" -B - <<'PY'
import errno
import socket
import time

for _ in range(150):
    with socket.socket() as probe:
        try:
            probe.bind(('127.0.0.1', 18086))
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    time.sleep(1)
else:
    raise RuntimeError('study port remains unavailable')
PY
        "$PY" -B operator_mac.py collect "$n"
    fi
    git add -- "evidence/$shard" "packed/evidence-$shard-server.log.gz"
    if ! git diff --cached --quiet -- "evidence/$shard" "packed/evidence-$shard-server.log.gz"; then
        git commit --only -qm "Seal constrained Qwen confirmation $shard" -- "evidence/$shard" "packed/evidence-$shard-server.log.gz"
    fi
    git push origin HEAD
done
