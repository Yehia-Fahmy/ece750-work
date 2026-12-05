#!/bin/sh
set -eu
assets=$1
lab=$2
cpp=$assets/source
build=$assets/build
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
/usr/bin/c++ -std=c++17 -O2 -I"$cpp/include" -I"$cpp/ggml/include" "$lab/qwen_grammar_test.cpp" -o "$tmp/grammar-test" "$build/src/libllama.a" "$build/ggml/src/libggml.a" "$build/ggml/src/libggml-cpu.a" "$build/ggml/src/ggml-blas/libggml-blas.a" -framework Accelerate "$build/ggml/src/ggml-metal/libggml-metal.a" "$build/ggml/src/libggml-base.a" -framework Foundation -framework Metal -framework MetalKit
for method in constrained decision; do
  if ! "$tmp/grammar-test" "$assets/Qwen3-14B-Q4_K_M.gguf" "$lab/$method.gbnf" "$method" > "$tmp/result" 2>"$tmp/log"; then
    tail -9 "$tmp/log"; exit 1
  fi
  cat "$tmp/result"
done
