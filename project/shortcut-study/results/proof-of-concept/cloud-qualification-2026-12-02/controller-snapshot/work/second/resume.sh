#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME/cloud32b"
D=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02
E="$PWD/evidence"
M=Qwen3-32B-Q4_K_M.gguf
mkdir "$E"
cp preflight-01/{image.id,model.sha256,nvidia-smi.txt,build.log} "$E/"
exec > "$E/setup.log" 2>&1
trap 'echo "$?" > "$E/exit-status"' EXIT
if docker info >/dev/null 2>&1; then DOCKER=(docker); else DOCKER=(sudo -n docker); fi
IMAGE=$(cat "$E/image.id")
"${DOCKER[@]}" run --rm --entrypoint cat "$IMAGE" /build/server.sha256 > "$E/server.sha256"
"${DOCKER[@]}" run --rm --entrypoint cat "$IMAGE" /build/packages.txt > "$E/packages.txt"
"${DOCKER[@]}" run --rm --entrypoint sha256sum "$IMAGE" -c /build/server.sha256
BIN_SHA=$(awk 'NF==2 && $2=="/build/bin/llama-server"{print $1}' "$E/server.sha256")
[[ "$BIN_SHA" =~ ^[a-f0-9]{64}$ ]]
"${DOCKER[@]}" run --rm --init --pid=host --gpus device=0 --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "$PWD/checkout:/study:ro" -v "$PWD/model:/models:ro" -v "$E:/cloud-study" "$IMAGE" python3 -B "/study/$D/cloud_operator.py" smoke --model "/models/$M" --server-sha256 "$BIN_SHA"
