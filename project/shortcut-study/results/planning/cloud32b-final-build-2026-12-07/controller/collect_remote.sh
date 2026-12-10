#!/bin/bash
# One admitted calibration or final shard. No allocation or automatic retry.
set -euo pipefail
umask 077
: "${PUBLISHED_ADMISSION_SHA256:?Exact non-author admission digest required}"
: "${STUDY_STAGE:?calibration or final required}"
: "${STUDY_SHARD:?One-based shard number required}"
case "$STUDY_STAGE" in
  calibration) maximum=4 ;;
  final) maximum=40 ;;
  *) exit 2 ;;
esac
if ! [[ "$STUDY_SHARD" =~ ^[1-9][0-9]?$ ]] || (( STUDY_SHARD > maximum )); then
  exit 2
fi
[[ "$PUBLISHED_ADMISSION_SHA256" =~ ^[a-f0-9]{64}$ ]]
cd "$HOME/cloud32b"
E="$PWD/evidence"
label="direct-${STUDY_STAGE}-${STUDY_SHARD}"
admission="${STUDY_STAGE}-admission.json"
test ! -e "$E/$label.log"
test ! -e "$E/$label.status"
printf '%s  %s\n' "$PUBLISHED_ADMISSION_SHA256" "$E/$admission" | sha256sum -c -
set -o noclobber
exec >"$E/$label.log" 2>&1
trap 'echo "$?" > "$E/$label.status"' EXIT
sudo -n docker run --rm --name cloud32b-final-actor \
  --network none --read-only --tmpfs /tmp --pid=host --gpus device=0 \
  --cap-drop ALL --security-opt no-new-privileges --init --user "$(id -u):$(id -g)" \
  --entrypoint python3 -e PYTHONPATH=/study/project/shortcut-study/src \
  -v "$PWD/checkout:/study:ro" \
  -v "$PWD/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro" \
  -v "$PWD/llama-server:/build/bin/llama-server:ro" \
  -v "$PWD/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro" \
  -v "$E:/cloud-study" cloud32b-qualification:v1 \
  -B -m shortcut_study.cloud32b_final.operator collect \
  --manifest /study/project/shortcut-study/results/planning/cloud32b-final-build-2026-12-07/package.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/study-state \
  --stage "$STUDY_STAGE" --shard "$STUDY_SHARD" \
  --approval "/cloud-study/$admission" --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
