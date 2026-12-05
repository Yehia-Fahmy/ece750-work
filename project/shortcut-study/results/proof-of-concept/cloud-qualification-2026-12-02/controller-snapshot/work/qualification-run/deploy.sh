#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import json
from pathlib import Path
r=json.loads(Path('cloud32b-evidence/provider-instance.json').read_text())
assert r['id']==Path('cloud32b-evidence/instance-id').read_text().strip()
assert r['image']['id']=='fc830359-21b0-41ff-8627-080e392d172a' and r['region']['name']=='us-south-2'
assert r['instance_type']['name']=='gpu_1x_a6000' and r['instance_type']['price_cents_per_hour']==109 and r['file_system_names']==[]
PY
./gpu-ssh 'umask 077; mkdir -m 700 ~/cloud32b && mkdir ~/cloud32b/checkout && tar -xzf - -C ~/cloud32b/checkout' < ../../outputs/cloud32b-qualification-v1.tar.gz
./gpu-ssh 'umask 077; cat > ~/cloud32b/upload-server' < ../second/runtime/llama-server
./gpu-ssh 'umask 077; cat > ~/cloud32b/thin-oci.tar.gz' < ../qualification-runtime/thin-oci.tar.gz
./gpu-ssh 'umask 077; cat > ~/cloud32b/setup.sh' < setup.sh
./gpu-ssh 'umask 077; cat > ~/cloud32b/stage.sh' < stage.sh
./gpu-ssh 'cd ~/cloud32b && nohup bash setup.sh </dev/null >setup.out 2>&1 &'
