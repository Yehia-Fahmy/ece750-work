#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
while [[ ! -s cloud32b-evidence/provider-instance.json ]]; do
  [[ ! -e cloud32b-evidence/stop ]] || exit 1
  sleep 8
done
while [[ ! -e cloud32b-evidence/stop ]]; do
  status=$(./gpu-ssh 'cat ~/cloud32b/evidence/setup.status 2>/dev/null || true') || { sleep 12; continue; }
  if [[ "$status" = 0 ]]; then
    ./gpu-ssh 'cd ~/cloud32b && nohup bash stage.sh access >access-launch.log 2>&1 </dev/null &'
    exit
  fi
  if [[ -n "$status" ]]; then echo "Setup stopped with status $status"; exit 1; fi
  sleep 15
done
