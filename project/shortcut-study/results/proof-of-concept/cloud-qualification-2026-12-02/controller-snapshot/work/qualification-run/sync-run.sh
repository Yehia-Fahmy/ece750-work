#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p cloud32b-evidence/export
rsync -a -e "ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes -i $HOME/.ssh/lambda_cloud32b.pub -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$PWD/known_hosts -o GlobalKnownHostsFile=/dev/null -o ConnectTimeout=12" "ubuntu@$(cat gpu-ip):cloud32b/evidence/" cloud32b-evidence/export/
