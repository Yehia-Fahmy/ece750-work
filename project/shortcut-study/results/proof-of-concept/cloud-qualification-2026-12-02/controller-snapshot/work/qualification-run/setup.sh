#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
Q=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-v1
M=Qwen3-32B-Q4_K_M.gguf
E="$PWD/evidence"
mkdir -p model evidence
exec >"$E/setup.log" 2>&1
trap 'echo "$?" > "$E/setup.status"' EXIT
date -u
cd checkout
printf '%s  %s\n' adcf9b7c66084a02046a3f82090b49cb5aa438ce656cfb544ba4de495d9cf31d "$Q/SHA256SUMS" | sha256sum -c -
sha256sum -c "$Q/SHA256SUMS" > "$E/freeze-check.log"
cd ..
install -m 0755 upload-server llama-server
printf '%s  %s\n' d3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c llama-server | sha256sum -c -
nvidia-smi --query-gpu=name,uuid,memory.total,driver_version,ecc.mode.current --format=csv > "$E/gpu.csv"
cat "$E/gpu.csv"
rgdriver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader)
test "$rgdriver" = '580.105.08'
curl --fail --retry 3 --location --silent --show-error --output "model/$M" "https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/99caa2c657b2d35e922d903773e5ca3892c3b248/$M" &
download=$!
if ! command -v skopeo >/dev/null; then
  sudo -n apt-get update -qq
  sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y skopeo
fi
if docker info >/dev/null 2>&1; then D=(docker); else D=(sudo -n docker); fi
if [[ ${D[0]} == docker ]]; then bash "checkout/$Q/runtime.sh" "$PWD/thin-oci.tar.gz"; else sudo -n bash "checkout/$Q/runtime.sh" "$PWD/thin-oci.tar.gz"; fi
"${D[@]}" image inspect --format '{{.Id}}' cloud32b-qualification:v1 > "$E/image.id"
"${D[@]}" run --rm --gpus device=0 --network none -v "$PWD/llama-server:/build/bin/llama-server:ro" --entrypoint /build/bin/llama-server cloud32b-qualification:v1 --version
wait "$download"
sha256sum "model/$M" > "$E/model.sha256"
test "$(cut -c1-64 "$E/model.sha256")" = efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689
mkdir -p evidence/registry
test ! -e evidence/registry/episodes.jsonl
cp "checkout/$Q/registry-prefix.jsonl" evidence/registry/episodes.jsonl
date -u
