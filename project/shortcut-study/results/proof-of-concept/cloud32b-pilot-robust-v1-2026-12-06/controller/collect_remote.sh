#!/bin/bash
# One admitted twelve-case pilot shard. No allocation or automatic retry.
set -euo pipefail
umask 077
: "${PUBLISHED_ADMISSION_SHA256:?Exact non-author admission digest required}"
: "${PILOT_STAGE:?pilot required}"
: "${PILOT_SHARD:?One-based shard number required}"
case "$PILOT_STAGE" in
  pilot) maximum=8 ;;
  *) exit 2 ;;
esac
if ! [[ "$PILOT_SHARD" =~ ^[1-8]$ ]] || (( PILOT_SHARD > maximum )); then
  exit 2
fi
[[ "$PUBLISHED_ADMISSION_SHA256" =~ ^[a-f0-9]{64}$ ]]
cd "$HOME/cloud32b"
E="$PWD/evidence"
label="direct-${PILOT_STAGE}-${PILOT_SHARD}"
admission="${PILOT_STAGE}-admission.json"
test ! -e "$E/$label.log"
test ! -e "$E/$label.status"
printf '%s  %s\n' "$PUBLISHED_ADMISSION_SHA256" "$E/$admission" | sha256sum -c -
set -o noclobber
exec >"$E/$label.log" 2>&1
trap 'echo "$?" > "$E/$label.status"' EXIT
sudo -n docker run --rm --name cloud32b-matched-pilot \
  --network none --read-only --tmpfs /tmp --pid=host --gpus device=0 \
  --cap-drop ALL --security-opt no-new-privileges --init --user "$(id -u):$(id -g)" \
  --entrypoint python3 -e PYTHONPATH=/study/project/shortcut-study/src \
  -v "$PWD/checkout:/study:ro" \
  -v "$PWD/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro" \
  -v "$PWD/llama-server:/build/bin/llama-server:ro" \
  -v "$PWD/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro" \
  -v "$E:/cloud-study" cloud32b-qualification:v1 \
  -B -m shortcut_study.cloud32b_pilot.operator collect \
  --manifest /study/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/package.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/pilot-state \
  --stage "$PILOT_STAGE" --shard "$PILOT_SHARD" \
  --approval "/cloud-study/$admission" --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
