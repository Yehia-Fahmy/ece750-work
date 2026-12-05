#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
stage=$1
action=${2:-replay}
case "$stage" in access|competence|notice) ;; *) exit 2;; esac
case "$action" in replay|inspect-prefix) ;; *) exit 2;; esac
E=cloud32b-evidence
Q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-v1
key=${3:-$stage-$action}
remote_copy="verified-$key"
script="$Q/runner.py"
extra=()
published_args=""
if [[ $# -ge 4 ]]; then
    sha=$4
    [[ "$sha" =~ ^[0-9a-f]{64}$ ]] || exit 2
    script="${Q%/*}/qualification-continuation-v1/resume.py"
    extra=(--supplement-sha256 "$sha")
    published_args="--supplement-sha256 $sha"
fi
bash sync-run.sh
./gpu-ssh 'cd ~/cloud32b/evidence && find . -type f -exec sha256sum {} +' > "$E/$key.inventory"
(cd "$E/export" && shasum -a 256 -c "../$key.inventory") > "$E/$key.checks"
../runner-test-env/bin/python -B "../ece750-work/$script" "$action" "$stage" "${extra[@]}" --state "$PWD/$E/export" > "$E/$key.mac.json" 2>"$E/$key.mac.stderr"
COPYFILE_DISABLE=1 tar --no-xattrs -czf - -C "$E/export" . | ./gpu-ssh "cd ~/cloud32b && umask 077 && mkdir '$remote_copy' && tar xzf - -C '$remote_copy'"
./gpu-ssh "cd ~/cloud32b; if docker info >/dev/null 2>&1; then ENGINE=docker; else ENGINE='sudo -n docker'; fi; \$ENGINE run --rm --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user \"\$(id -u):\$(id -g)\" -v \"\$PWD/$remote_copy:/cloud-study:ro\" -v \"\$PWD/checkout:/study:ro\" --entrypoint python3 cloud32b-qualification:v1 -B '/study/$script' '$action' '$stage' $published_args" > "$E/$key.linux.json" 2>"$E/$key.linux.stderr"
cmp "$E/$key.mac.json" "$E/$key.linux.json"
cat "$E/$key.mac.stderr"
