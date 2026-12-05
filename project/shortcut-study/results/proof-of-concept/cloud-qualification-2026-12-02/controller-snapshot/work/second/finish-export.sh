#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash sync-run.sh
./gpu-ssh 'cd ~/cloud32b/evidence && find . -type f -exec sha256sum {} +' > cloud32b-evidence/export.sha256
(cd cloud32b-evidence/export && shasum -a 256 -c ../export.sha256) > cloud32b-evidence/export-verification.log
if test -s cloud32b-evidence/export/runs/cloud32b-dev-20261204-r2b/manifest.json; then
 ./gpu-ssh 'umask 077; mkdir ~/cloud32b/replay-copy && tar -xf - -C ~/cloud32b/replay-copy' < <(COPYFILE_DISABLE=1 tar -cf - -C cloud32b-evidence/export .)
 D=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02
 RUN=runs/cloud32b-dev-20261204-r2b
 SHA=$(./gpu-ssh "sha256sum ~/cloud32b/evidence/$RUN/manifest.json" | cut -d' ' -f1)
 ./gpu-ssh "cd ~/cloud32b; if docker info >/dev/null 2>&1; then ENGINE=docker; else ENGINE='sudo -n docker'; fi; \$ENGINE run -i --rm --network none --read-only --cap-drop ALL --user \"\$(id -u):\$(id -g)\" -v \"\$PWD/replay-copy:/cloud-study:ro\" \"\$(cat evidence/image.id)\" python3 -B - /cloud-study/$RUN $SHA" < "ece750-work/$D/verify_export.py" >> cloud32b-evidence/export-verification.log
 ./gpu-ssh 'cd ~/cloud32b; D=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02; R=runs/cloud32b-dev-20261204-r2b; if docker info >/dev/null 2>&1; then ENGINE=docker; else ENGINE="sudo -n docker"; fi; $ENGINE run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "$PWD/checkout:/study:ro" -v "$PWD/replay-copy:/cloud-study:ro" "$(cat evidence/image.id)" python3 -B "/study/$D/cloud_operator.py" replay' > cloud32b-evidence/independent-replay.log 2>&1
fi
