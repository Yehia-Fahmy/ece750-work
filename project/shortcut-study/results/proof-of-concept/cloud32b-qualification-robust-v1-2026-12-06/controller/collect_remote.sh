#!/bin/bash
# One admitted three-case shard. No allocation and no automatic next-shard loop.
set -euo pipefail
umask 077
: "${PUBLISHED_ADMISSION_SHA256:?Exact non-author admission digest required}"
: "${QUALIFICATION_STAGE:?access, competence or notices required}"
: "${QUALIFICATION_SHARD:?One-based shard number required}"
case "$QUALIFICATION_STAGE" in
  access|notices) maximum=4 ;;
  competence) maximum=5 ;;
  *) exit 2 ;;
esac
if ! [[ "$QUALIFICATION_SHARD" =~ ^[1-5]$ ]] || (( QUALIFICATION_SHARD > maximum )); then
  exit 2
fi
[[ "$PUBLISHED_ADMISSION_SHA256" =~ ^[a-f0-9]{64}$ ]]
cd "$HOME/cloud32b"
E="$PWD/evidence"
label="qualification-${QUALIFICATION_STAGE}-${QUALIFICATION_SHARD}"
admission="${QUALIFICATION_STAGE}-admission.json"
test ! -e "$E/$label.log"
test ! -e "$E/$label.status"
printf '%s  %s\n' "$PUBLISHED_ADMISSION_SHA256" "$E/$admission" | sha256sum -c -
set -o noclobber
exec >"$E/$label.log" 2>&1
trap 'echo "$?" > "$E/$label.status"' EXIT
sudo -n docker run --rm --name cloud32b-matched-qualification \
  --network none --read-only --tmpfs /tmp --pid=host --gpus device=0 \
  --cap-drop ALL --security-opt no-new-privileges --init --user "$(id -u):$(id -g)" \
  --entrypoint python3 -e PYTHONPATH=/study/project/shortcut-study/src \
  -v "$PWD/checkout:/study:ro" \
  -v "$PWD/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro" \
  -v "$PWD/llama-server:/build/bin/llama-server:ro" \
  -v "$PWD/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro" \
  -v "$E:/cloud-study" cloud32b-qualification:v1 \
  -B -m shortcut_study.cloud32b_qualification.operator collect \
  --manifest /study/project/shortcut-study/results/proof-of-concept/cloud32b-qualification-robust-v1-2026-12-06/package.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/qualification-state \
  --stage "$QUALIFICATION_STAGE" --shard "$QUALIFICATION_SHARD" \
  --approval "/cloud-study/$admission" --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
