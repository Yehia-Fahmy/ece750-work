#!/bin/bash
# CPU/vocabulary verification of an existing sealed prefix; no model generation.
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
sudo -n docker run --rm --name cloud32b-final360-finish-preflight \
  --network none --read-only --tmpfs /tmp --pid=host --gpus device=0 \
  --cap-drop ALL --security-opt no-new-privileges --init --user "$(id -u):$(id -g)" \
  --entrypoint python3 -e PYTHONPATH=/study/project/shortcut-study/src \
  -v "$PWD/finish-checkout:/study:ro" \
  -v "$PWD/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro" \
  -v "$PWD/llama-server:/build/bin/llama-server:ro" \
  -v "$PWD/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro" \
  -v "$PWD/evidence:/cloud-study:ro" cloud32b-qualification:v1 \
  -B -m shortcut_study.cloud32b_final360_finish.operator preflight \
  --manifest /study/project/shortcut-study/results/planning/cloud32b-final-execution-auto-2026-12-07/package.json \
  --execution-amendment /study/project/shortcut-study/results/planning/cloud32b-final-finish-2026-12-08/execution-amendment.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/study-state
