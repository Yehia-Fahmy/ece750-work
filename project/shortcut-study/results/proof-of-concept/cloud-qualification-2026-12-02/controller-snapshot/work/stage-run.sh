#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
./gpu-ssh 'umask 077; mkdir -m 700 ~/cloud32b && mkdir ~/cloud32b/checkout && tar -xf - -C ~/cloud32b/checkout' < cloud-input.tar
./gpu-ssh 'umask 077; cat > ~/cloud32b/remote-run.sh && chmod 700 ~/cloud32b/remote-run.sh' < remote-run.sh
./gpu-ssh 'cd ~/cloud32b && nohup ./remote-run.sh </dev/null > startup.log 2>&1 &'
