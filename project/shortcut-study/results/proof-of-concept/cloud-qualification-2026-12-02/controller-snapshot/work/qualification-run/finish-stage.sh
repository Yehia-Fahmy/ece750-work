#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
stage=$1
status="cloud32b-evidence/export/control/$stage.status"
while [[ ! -s "$status" ]]; do
  [[ ! -e cloud32b-evidence/stop ]] || exit 1
  sleep 8
done
if [[ "$(cat "$status")" == 0 ]]; then
    bash verify-stage.sh "$stage" replay
else
    bash verify-stage.sh "$stage" inspect-prefix
fi
