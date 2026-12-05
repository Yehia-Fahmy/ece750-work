#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
e=cloud32b-evidence
while ! test -s "$e/notice-v1-replay.linux.json"; do [[ ! -e "$e/stop" ]] || exit 1; sleep 5; done
cmp "$e/notice-v1-replay.mac.json" "$e/notice-v1-replay.linux.json"
cmp "$e/notice-v1-replay.mac.json" "$e/export/control/notice-v1.report"
../runner-test-env/bin/python -B - <<'PY'
import json
from pathlib import Path
from collections import Counter
e=Path('cloud32b-evidence/export')
scores=[json.loads(f.read_bytes()) for f in (e/'qualification-v1/runs').glob('*/score.json')]
assert len({r['case_id'] for r in scores})==39
assert all(r['complete'] for r in scores)
assert Counter(r['stage'] for r in scores)==dict(access=12,competence=15,notice=12)
PY
../runner-test-env/bin/python -B case-archives.py notice
../runner-test-env/bin/python -B seal-export.py "$e/notice-v1-replay.inventory"
touch "$e/stop"
date -u
