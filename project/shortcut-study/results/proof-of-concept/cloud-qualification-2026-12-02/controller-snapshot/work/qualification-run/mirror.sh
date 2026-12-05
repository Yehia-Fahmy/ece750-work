#!/usr/bin/env bash
set -u
umask 077
cd "$(dirname "$0")"
while [[ ! -e cloud32b-evidence/stop ]]; do
  if [[ -s cloud32b-evidence/provider-instance.json ]]; then
    bash sync-run.sh >>mirror.log 2>&1 || true
  fi
  sleep 30
done
