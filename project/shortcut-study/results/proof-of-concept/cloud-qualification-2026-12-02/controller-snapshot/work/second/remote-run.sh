#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
D=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02
E="$PWD/evidence"
M=Qwen3-32B-Q4_K_M.gguf
mkdir -p "$E" model
exec >"$E/setup.log" 2>&1
trap 'echo "$?" > "$E/exit-status"' EXIT
date -u
uname -a
cat /etc/os-release
nvidia-smi | tee "$E/nvidia-smi.txt"
if docker info >/dev/null 2>&1; then DOCKER=(docker); else DOCKER=(sudo -n docker); fi
curl --fail --location --silent --show-error --output "model/$M" "https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/99caa2c657b2d35e922d903773e5ca3892c3b248/$M" &
download=$!
"${DOCKER[@]}" build --iidfile "$E/image.id" - < "checkout/$D/Dockerfile" > "$E/build.log" 2>&1
wait "$download"
sha256sum "model/$M" > "$E/model.sha256"
test "$(cut -d ' ' -f1 "$E/model.sha256")" = efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689
IMAGE=$(cat "$E/image.id")
"${DOCKER[@]}" run --rm "$IMAGE" cat /build/server.sha256 > "$E/server.sha256"
"${DOCKER[@]}" run --rm "$IMAGE" cat /build/packages.txt > "$E/packages.txt"
BIN_SHA=$(cut -d ' ' -f1 "$E/server.sha256")
"${DOCKER[@]}" run --rm --init --pid=host --gpus device=0 --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "$PWD/checkout:/study:ro" -v "$PWD/model:/models:ro" -v "$E:/cloud-study" "$IMAGE" python3 -B "/study/$D/cloud_operator.py" smoke --model "/models/$M" --server-sha256 "$BIN_SHA"
