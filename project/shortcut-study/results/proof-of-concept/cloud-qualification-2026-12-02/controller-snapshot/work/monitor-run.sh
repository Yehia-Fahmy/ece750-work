#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
while ! test -f cloud32b-evidence/export/exit-status; do
 if bash sync-run.sh; then
  if test -f cloud32b-evidence/export/exit-status; then break; fi
  if test -f cloud32b-evidence/export/build.log; then tail -c 650 cloud32b-evidence/export/build.log | tail -2; fi
 fi
 sleep 25
done
bash finish-export.sh
