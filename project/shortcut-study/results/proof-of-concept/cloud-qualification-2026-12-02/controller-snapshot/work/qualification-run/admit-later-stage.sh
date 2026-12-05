#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-run-2026-12-04
stage=$1
case "$stage" in competence|notice) ;; *) exit 2;; esac
repo=../ece750-work
receipt="$q/reviews/access-review.json"
sha=$(git -C "$repo" show "origin/codex/cloud-qualification:$receipt" | shasum -a 256 | awk '{print $1}')
test "$sha" = "$(shasum -a 256 cloud32b-evidence/access-review.json | awk '{print $1}')"
./gpu-ssh "umask 077; cd ~/cloud32b; if test -f evidence/control/access-review.json; then test '$sha' = \"\$(sha256sum evidence/control/access-review.json | cut -d' ' -f1)\"; else cat > evidence/control/access-review.json; fi" < cloud32b-evidence/access-review.json
./gpu-ssh "cd ~/cloud32b && nohup bash stage.sh '$stage' '$sha' </dev/null > '$stage-launch.log' 2>&1 &"
