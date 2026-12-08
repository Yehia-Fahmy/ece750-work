#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
E="$PWD/evidence"
Q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-v1
M=Qwen3-32B-Q4_K_M.gguf
mkdir -p "$E" model
test ! -e "$E/study-state"
test ! -e "$E/direct-final-1.log"
test ! -e "$E/setup.log"
test ! -e "$E/setup.status"
set -o noclobber
exec >"$E/setup.log" 2>&1
download=''
cleanup() {
  status=$?
  if [[ -n "$download" ]]; then
    kill "$download" 2>/dev/null || true
    wait "$download" 2>/dev/null || true
  fi
  printf '%s\n' "$status" > "$E/setup.status"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
date -u
test "$(git -C checkout rev-parse HEAD)" = "${FROZEN_SOURCE_REVISION:?Pinned execution commit required}"
nvidia-smi --query-gpu=name,uuid,memory.total,driver_version,ecc.mode.current --format=csv > "$E/gpu.csv"
test "$(nvidia-smi --query-gpu=driver_version --format=csv,noheader)" = 580.105.08
printf '%s  %s\n' d3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c llama-server 230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610 cloud32b-vocabulary | sha256sum -c -
if ! command -v skopeo >/dev/null; then
  sudo -n apt-get update -qq
  sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y skopeo
fi
layout="$PWD/restore"
test ! -e "$layout"
curl --fail --continue-at - --retry 3 --location --silent --show-error --output "model/$M" "https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/99caa2c657b2d35e922d903773e5ca3892c3b248/$M" &
download=$!
q="$PWD/checkout/$Q"
mkdir -p "$layout/image"
printf '%s  %s\n' 1e1ce0af1a764d05ff3cf74929b78758a9c785779e3628b55e02d10a896ccf63 thin-oci.tar.gz | sha256sum -c -
tar xzf thin-oci.tar.gz -C "$layout/image"
skopeo copy --src-no-creds docker://docker.io/nvidia/cuda@sha256:4b9ed5fa8361736996499f64ecebf25d4ec37ff56e4d11323ccde10aa36e0c43 "oci:$layout/base"
python3 "$q/oci_layers.py" restore "$layout/image" "$layout/base"
skopeo inspect --raw "oci:$layout/image" > "$E/oci-manifest.json"
printf '%s  %s\n' bb7c95f15dc48cd1d75ce460498fa24a43bb7546ee3af5be6e001d6a3bb55451 "$E/oci-manifest.json" | sha256sum -c -
python3 - "$layout/image" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])/'index.json'
index=json.loads(p.read_text())
assert len(index['manifests'])==1
manifest=index['manifests'][0]
assert manifest['digest']=='sha256:bb7c95f15dc48cd1d75ce460498fa24a43bb7546ee3af5be6e001d6a3bb55451'
manifest.setdefault('annotations',{})['org.opencontainers.image.ref.name']='docker.io/library/cloud32b-qualification:v1'
p.write_text(json.dumps(index))
PY
tar -cf - -C "$layout/image" oci-layout index.json blobs | sudo -n docker image load
sudo -n docker image inspect cloud32b-qualification:v1 > "$E/loaded-image.json"
sudo -n docker image inspect --format '{{.Id}}' cloud32b-qualification:v1 > "$E/image.id"
python3 - "$E" "$layout/image" <<'PY'
import hashlib,json,sys
from pathlib import Path
e,d=map(Path,sys.argv[1:])
manifest=json.loads((e/'oci-manifest.json').read_text())
config='sha256:a28d540b39f798796c92fa8ec16c8fd2f16a467cb279fadad599abc30a07569a'
assert manifest['config']['digest']==config
b=(d/'blobs/sha256'/config[7:]).read_bytes()
assert hashlib.sha256(b).hexdigest()==config[7:]
i=json.loads((e/'loaded-image.json').read_text())[0]
descriptor=i.get('Descriptor',{}).get('digest')
assert i['Id']==config or descriptor=='sha256:bb7c95f15dc48cd1d75ce460498fa24a43bb7546ee3af5be6e001d6a3bb55451',(i['Id'],descriptor)
assert i['RootFS']['Layers']==json.loads(b)['rootfs']['diff_ids']
print('Loaded config and ordered filesystem layer digests verified.')
PY
sudo -n docker run --rm --network none --entrypoint dpkg-query cloud32b-qualification:v1 -W > "$E/packages.txt"
printf '%s  %s\n' 3eb631a259440c4e4efff46c2a0ec4f293174f056a98a13a5b175515ac777ffb "$E/packages.txt" | sha256sum -c -
sudo -n docker run --rm --gpus device=0 --network none -v "$PWD/llama-server:/build/bin/llama-server:ro" --entrypoint /build/bin/llama-server cloud32b-qualification:v1 --version
wait "$download"
download=''
sha256sum "model/$M" > "$E/model.sha256"
test "$(cut -c1-64 "$E/model.sha256")" = efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689
mkdir -p evidence/study-state
cp checkout/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/assets-container.json evidence/assets-container.json
sudo -n docker run --rm --network none --read-only --tmpfs /tmp --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges --entrypoint python3 \
  -e PYTHONPATH=/study/project/shortcut-study/src -v "$PWD/checkout:/study:ro" \
  cloud32b-qualification:v1 -B -m shortcut_study.cloud32b_final360_auto.operator verify /study/project/shortcut-study/results/planning/cloud32b-final-execution-auto-2026-12-07/package.json > "$E/package-verification.txt"
printf '%s' '<think>' | ./cloud32b-vocabulary "model/$M" tokenize > "$E/vocabulary-check.txt" 2> "$E/vocabulary-load.log"
test "$(cat "$E/vocabulary-check.txt")" = 151667
date -u
