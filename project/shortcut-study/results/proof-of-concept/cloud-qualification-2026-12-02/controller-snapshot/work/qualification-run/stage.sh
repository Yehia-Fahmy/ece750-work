#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
Q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-v1
M=Qwen3-32B-Q4_K_M.gguf
stage=$1
case "$stage" in access|competence|notice) ;; *) exit 2;; esac
test "$(cat evidence/setup.status)" = 0
mkdir -p evidence/control
test ! -e "evidence/control/$stage.start"
date -u > "evidence/control/$stage.start"
trap 'echo "$?" > "evidence/control/$stage.status"' EXIT
if docker info >/dev/null 2>&1; then D=(docker); else D=(sudo -n docker); fi
review=()
if [[ $stage != access ]]; then review=(--access-review /cloud-study/control/access-review.json --review-sha256 "$2"); fi
"${D[@]}" run --rm --init --pid=host --gpus device=0 --network none --read-only --tmpfs /tmp \
 --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
 -v "$PWD/llama-server:/build/bin/llama-server:ro" -v "$PWD/checkout:/study:ro" -v "$PWD/model:/models:ro" -v "$PWD/evidence:/cloud-study" \
 --entrypoint python3 cloud32b-qualification:v1 -B "/study/$Q/runner.py" collect "$stage" --model "/models/$M" "${review[@]}" \
 >"evidence/control/$stage.report" 2>"evidence/control/$stage.stderr"
