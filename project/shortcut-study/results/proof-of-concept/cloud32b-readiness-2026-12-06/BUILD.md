# Native vocabulary build provenance

The WSL host had no CMake, C++ compiler or Docker. `sudo -n` required interactive authentication. Instead of changing system packages, 43 Ubuntu packages were downloaded through APT and extracted with `dpkg-deb -x` into `/tmp/cloud32b-toolchain/root`. Their exact names, versions, architectures and SHA-256 values are in [toolchain-packages.json](build/toolchain-packages.json). Total package download was 93.8 MB. No package installation scripts ran.

The source was fetched into `/tmp/cloud32b-llama-source` at exact upstream commit `8bb3cf0d216a5ae48360179f2931daf284be4d01`; the build script checks HEAD, tracked changes and untracked source files. Source and build directories are separate. GCC 15.2.0 and CMake 4.2.3 were used. The successful build command, from this repository root, was:

```sh
env PATH=/tmp/cloud32b-toolchain/root/usr/bin:/usr/bin:/bin \
  LD_LIBRARY_PATH=/tmp/cloud32b-toolchain/root/usr/lib/x86_64-linux-gnu \
  CC=/tmp/cloud32b-toolchain/root/usr/bin/gcc \
  CXX=/tmp/cloud32b-toolchain/root/usr/bin/g++ \
  CFLAGS=--sysroot=/tmp/cloud32b-toolchain/root \
  CXXFLAGS=--sysroot=/tmp/cloud32b-toolchain/root \
  LDFLAGS=-static \
  sh project/shortcut-study/src/shortcut_study/cloud32b_matched/build-vocabulary.sh \
  /tmp/cloud32b-llama-source /tmp/cloud32b-vocabulary-build
```

The initial [build.log](build/build.log) preserves the static/OpenMP link failure. [build-static.log](build/build-static.log), [CMakeCache.txt](build/CMakeCache.txt) and [link.txt](build/link.txt) record the successful build with `GGML_OPENMP=OFF`. CUDA, Metal, BLAS, backend dynamic loading, native architecture detection and shared-library output are disabled. The resulting ELF is statically linked x86-64, BuildID `b1811716b6f01210ff5ef18fc9ab036d00e28fc7`. A `dlopen` linker warning is preserved; the helper's vocabulary-only entry point does not load backend plugins. Do not infer full llama.cpp portability from this small utility.

The executable's SHA-256 is `230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610`. It is retained at `project/shortcut-study/assets/runtime/cloud32b-vocabulary-20261206/cloud32b-vocabulary` in this worktree, outside Git tracking. Copy this exact artifact as a new read-only executable mount for deployment, or rebuild and independently review any changed hash. The old CUDA server binary and frozen scientific image are unchanged.

Validation invoked the executable without the extracted compiler/library environment. Actual model loading logs confirm `vocab only - skipping tensors`. The native-source build and model hash are bound by the independent review. Before a paid run, run its tokenization check on the restored target host as well; CPU success here does not measure CUDA behavior.
