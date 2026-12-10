#!/bin/bash
# Offline reconstruction only; no actor server or network is available.
set -euo pipefail
R=/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
manifest=/study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json
if [[ "${1:-}" == --verify && $# == 1 ]]; then
  args=(verify "$manifest")
  extra=()
elif [[ $# == 0 ]]; then
  : "${CLOUD32B_SMOKE_EVIDENCE:?Set the retained WSL controller directory}"
  test -d "$CLOUD32B_SMOKE_EVIDENCE/export-final/development-state/development/shard-001"
  (cd "$CLOUD32B_SMOKE_EVIDENCE/export-final"; sha256sum --quiet -c ../export-final.sha256) >&2
  extra=(--ro-bind "$CLOUD32B_SMOKE_EVIDENCE/export-final" /cloud-study)
  args=(replay "$manifest" /cloud-study/development-state/development/shard-001)
else
  echo 'Use --verify, or no arguments for the retained single development shard.' >&2
  exit 2
fi
exec bwrap --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
  --symlink usr/lib64 /lib64 --ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --dev /dev \
  --ro-bind "$R/study" /study \
  --ro-bind /home/yehia/ece750-work/project/shortcut-study/assets/models/Qwen3-32B-Q4_K_M.gguf /models/Qwen3-32B-Q4_K_M.gguf \
  --ro-bind "$R/llama-server" /build/bin/llama-server \
  --ro-bind "$repo/project/shortcut-study/assets/runtime/cloud32b-vocabulary-20261206/cloud32b-vocabulary" /build/bin/cloud32b-vocabulary \
  "${extra[@]}" --tmpfs /tmp --unshare-all --die-with-parent --chdir /study \
  --setenv PYTHONPATH /study/project/shortcut-study/src \
  /usr/bin/python3 -B -m shortcut_study.cloud32b_matched.smoke "${args[@]}"
