#!/usr/bin/env bash
# Restore the prospectively frozen image on a Linux CPU host or the approved VM.
set -euo pipefail
if [ "$#" -ne 1 ]; then echo 'usage: runtime.sh /absolute/path/to/thin-oci.tar.gz' >&2; exit 2; fi
cd "$(dirname "$0")"
readarray -t pin < <(python3 -c 'import json; r=json.load(open("runtime.json")); print(r["delta_sha256"],r["base_ref"],r["manifest_sha256"],r["config_sha256"],sep="\n")')
archive=$1
printf '%s  %s\n' "${pin[0]}" "$archive" | sha256sum -c -
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir "$temp/runtime"
tar xzf "$archive" -C "$temp/runtime"
skopeo copy "docker://${pin[1]}" "oci:$temp/base"
python3 oci_layers.py restore "$temp/runtime" "$temp/base"
skopeo inspect --raw "oci:$temp/runtime" > "$temp/manifest"
printf '%s  %s\n' "${pin[2]}" "$temp/manifest" | sha256sum -c -
skopeo copy "oci:$temp/runtime" docker-daemon:cloud32b-qualification:v1
test "$(docker image inspect --format '{{.Id}}' cloud32b-qualification:v1)" = "sha256:${pin[3]}"
