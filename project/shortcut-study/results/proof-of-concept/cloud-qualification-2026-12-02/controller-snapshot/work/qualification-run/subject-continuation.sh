#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
Q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-continuation-v1
stage=$1
action=$2
sha=$3
review=$4
iid=$5
decision=${6:-}
suffix=${7:-v1}
case "$stage:$action" in competence:propose|competence:collect|notice:propose|notice:collect) ;; *) exit 2;; esac
if docker info >/dev/null 2>&1; then D=(docker); else D=(sudo -n docker); fi
args=(--supplement-sha256 "$sha" --access-review /cloud-study/control/access-review.json --review-sha256 "$review" --instance-id "$iid")
gpu=()
mode=ro
if [[ $action == collect ]]; then
  log="evidence/control/$stage-$suffix"
  test ! -e "$log.start"
  date -u > "$log.start"
  trap 'echo "$?" > "$log.status"' EXIT
  exec > "$log.report" 2>"$log.stderr"
  args+=(--model /models/Qwen3-32B-Q4_K_M.gguf --decision "/cloud-study/control/$stage-$suffix.decision.json" --decision-sha256 "$decision")
  gpu=(--gpus device=0 --pid=host)
  mode=rw
fi
"${D[@]}" run --rm --init "${gpu[@]}" --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
-v "$PWD/checkout:/study:ro" -v "$PWD/llama-server:/build/bin/llama-server:ro" -v "$PWD/evidence:/cloud-study:$mode" -v "$PWD/model:/models:ro" \
--entrypoint python3 cloud32b-qualification:v1 -B "/study/$Q/resume.py" "$action" "$stage" "${args[@]}"
