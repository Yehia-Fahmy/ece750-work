#!/bin/sh
# CPU only. Supply an already downloaded source checkout; no network or GPU use.
set -eu
source_root=$(realpath "$1")
build_root=$(realpath -m "$2")
port_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test "$(git -C "$source_root" rev-parse HEAD)" = 8bb3cf0d216a5ae48360179f2931daf284be4d01
git -C "$source_root" diff --exit-code HEAD --
test -z "$(git -C "$source_root" ls-files --others --exclude-standard)"
cmake -S "$port_root" -B "$build_root" -DLLAMA_SOURCE="$source_root" -DCMAKE_BUILD_TYPE=Release
cmake --build "$build_root" --target cloud32b-vocabulary -j2
sha256sum "$build_root/cloud32b-vocabulary"
