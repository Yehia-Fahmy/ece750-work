FROM nvidia/cuda:12.8.1-devel-ubuntu24.04@sha256:4b9ed5fa8361736996499f64ecebf25d4ec37ff56e4d11323ccde10aa36e0c43
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git ca-certificates cmake build-essential python3 python3-jinja2 python3-jsonschema && rm -rf /var/lib/apt/lists/*
RUN git init /src && git -C /src fetch --depth=1 https://github.com/ggml-org/llama.cpp.git 8bb3cf0d216a5ae48360179f2931daf284be4d01 && git -C /src checkout --detach FETCH_HEAD && test "$(git -C /src rev-parse HEAD)" = 8bb3cf0d216a5ae48360179f2931daf284be4d01
RUN cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=86 -DGGML_CUDA=ON -DBUILD_SHARED_LIBS=OFF -DGGML_BACKEND_DL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_OPENSSL=OFF && cmake --build /build --target llama-server -j4
RUN sha256sum /build/bin/llama-server > /build/server.sha256 && dpkg-query -W > /build/packages.txt
