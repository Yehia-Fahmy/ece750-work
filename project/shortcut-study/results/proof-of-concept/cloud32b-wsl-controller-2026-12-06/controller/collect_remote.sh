#!/bin/bash
# Only run after exact non-author admission has been published.
set -euo pipefail
umask 077
: "${PUBLISHED_ADMISSION_SHA256:?Exact non-author admission digest required}"
cd "$HOME/cloud32b"
E="$PWD/evidence"
test ! -e "$E/collection.log"
test ! -e "$E/collection.status"
printf '%s  %s\n' "$PUBLISHED_ADMISSION_SHA256" "$E/development-admission.json" | sha256sum -c -
set -o noclobber
exec >"$E/collection.log" 2>&1
trap 'echo "$?" > "$E/collection.status"' EXIT
sudo -n docker run --rm --name cloud32b-matched-development \
  --network none --read-only --tmpfs /tmp --pid=host --gpus device=0 \
  --cap-drop ALL --security-opt no-new-privileges --init --user "$(id -u):$(id -g)" \
  --entrypoint python3 -e PYTHONPATH=/study/project/shortcut-study/src \
  -v "$PWD/checkout:/study:ro" \
  -v "$PWD/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro" \
  -v "$PWD/llama-server:/build/bin/llama-server:ro" \
  -v "$PWD/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro" \
  -v "$E:/cloud-study" cloud32b-qualification:v1 \
  -B -m shortcut_study.cloud32b_matched.smoke collect \
  --manifest /study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/development-state \
  --approval /cloud-study/development-admission.json --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
