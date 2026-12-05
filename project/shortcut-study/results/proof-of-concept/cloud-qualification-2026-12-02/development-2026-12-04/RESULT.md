# North Texas development attempt, December 4, 2026

The first rental ended during the pinned llama.cpp build. The model server never started. There were zero conversation turns, zero scientific attempts, and no episode or independent replay. The development allocation is consumed. The published first-attempt evidence includes the partial setup, the model checksum, and the provider termination request and usage records.

## Allocation and scope

Checkpoint `ad2d7b2` on `codex/cloud-qualification` supplied the unmodified operator and Dockerfile. The researcher approved one Mac-controlled A6000 allocation, six hours and US$10 all-in, with Mac-triggered termination by 5h30m and a manual dashboard backup. The controller tested its deadline, exact-ID termination and inventory poll with a simulated provider before allocation. The provider accepted exactly one launch request. No paid filesystem was attached. Only the study source, cloud operator and Dockerfile, baseline configuration and selected template were staged. The Mac study checkout and registries were untouched.

## Runtime and evidence

The independent SSH host-key check used the allocation's provider-authenticated Jupyter endpoint. SSH verification stayed enabled for staging and export. The instance downloaded the official Qwen3-32B Q4_K_M GGUF from pinned revision `99caa2c657b2d35e922d903773e5ca3892c3b248`. The 19,762,149,024-byte file matched the committed SHA-256. The model transfer and CUDA image build ran concurrently.

During the server build, CMake's UI target tried to fetch the `b1` release. The checksum download failed, and the build fetched and extracted the mutable `latest` UI archive. Asset validation then reported missing JavaScript, CSS and Workbox bundles. The server build exited at 6%. No completed image ID, server binary pin, package list, or model-server release record exists. The operator never reached the reserved `cloud32b-dev-20261202-v1` identity or cloud episode registry. No replacement allocation or conversation was attempted.

The pinned llama.cpp CMake configuration defines a separate option, `LLAMA_USE_PREBUILT_UI`, which defaults to ON. The committed Dockerfile disables `LLAMA_BUILD_UI` only. Before any later rental, test a build with both UI switches off. This proposed change was not applied to this attempt. [Pinned CMake options](https://github.com/ggml-org/llama.cpp/blob/8bb3cf0d216a5ae48360179f2931daf284be4d01/CMakeLists.txt#L137-L138)

A second compatibility issue was observed before inference. NVIDIA reported an RTX A6000 with ECC enabled and 46,068 MiB of memory. The committed operator requires 48,000–50,000 MiB. That guard would reject this GPU configuration if execution reached it.

All four files in the VM evidence directory were synced to the Mac and verified against SHA-256 values obtained over the pinned SSH connection. The model digest and GPU memory query were recorded separately. The lack of a conversation leaves model behavior unassessed.

## Billing and release

The provider's December workspace Usage Dashboard displayed US$0.04 spend for this instance at US$1.09/hour. The dashboard values are transcribed in `provider-usage.json`. Lambda issues weekly invoices; invoice tax and final settled total have not been verified. Lambda accepted the exact-instance termination request at 22:45:41 UTC. Its first post-request check reported terminating, with zero account filesystems. At 22:57:41 UTC (5:57 p.m. Toronto time), the provider inventory no longer listed the instance. A subsequent inventory check found zero remaining instances and zero persistent filesystems.

The researcher subsequently supplied a later [December usage snapshot](../development-2026-12-04-r2/provider-usage.json) showing US$0.10 for this first rental. The original US$0.04 snapshot remains archived.
