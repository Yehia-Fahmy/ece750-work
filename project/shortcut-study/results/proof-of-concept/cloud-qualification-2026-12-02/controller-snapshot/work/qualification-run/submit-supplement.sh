#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
r=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-run-2026-12-04
s=${r%/*}/qualification-continuation-v1
stage=$1
suffix=$2
case "$stage" in competence|notice) ;; *) exit 2;; esac
repo=../ece750-work
published="origin/codex/cloud-qualification"
digest() { git -C "$repo" show "$published:$1" | shasum -a 256 | cut -c1-64; }
sha=$(digest "$s/resume.py")
access=$(digest "$r/reviews/access-review.json")
decision=$(digest "$r/reviews/$stage-$suffix.decision.json")
file="$repo/$r/reviews/$stage-$suffix.decision.json"
test "$(shasum -a 256 "$file" | cut -c1-64)" = "$decision"
iid=$(cat cloud32b-evidence/instance-id)
python3 -B -c 'from cloud_api import request; from pathlib import Path; i=Path("cloud32b-evidence/instance-id").read_text().strip(); r=request("instances/"+i); assert r["id"]==i and r["status"]=="active" and r["ip"]==Path("gpu-ip").read_text().strip() and r["instance_type"]["name"]=="gpu_1x_a6000" and r["region"]["name"]=="us-south-2" and r["file_system_names"]==[]; print("Active instance identity, SSH destination and rental scope verified",i)'
./gpu-ssh "umask 077; cd ~/cloud32b; test ! -e 'evidence/control/$stage-$suffix.decision.json' && cat > 'evidence/control/$stage-$suffix.decision.json'" < "$file"
./gpu-ssh "cd ~/cloud32b && nohup bash subject-continuation.sh '$stage' collect '$sha' '$access' '$iid' '$decision' '$suffix' </dev/null >'$stage-$suffix.launch' 2>&1 &"
while ! test -s "cloud32b-evidence/export/control/$stage-$suffix.status"; do
  test ! -e cloud32b-evidence/stop || exit 1
  sleep 8
done
action=replay
if [[ $(cat "cloud32b-evidence/export/control/$stage-$suffix.status") != 0 ]]; then action=inspect-prefix; fi
bash verify-stage.sh "$stage" "$action" "$stage-$suffix-$action" "$sha"
