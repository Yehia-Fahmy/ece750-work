# Second A6000 development rental

The researcher approved one additional development rental after the CPU-hosted CUDA build and ECC regression tests passed. The budget is US$10 all-in and six hours from allocation, with termination initiated by 5h30m. This attempt uses the separate identity `cloud32b-dev-20261204-r2`. The first rental and its logs remain archived in the adjacent first-attempt directory.

The read-only Lambda API showed one RTX A6000 48 GB available in North Texas at 109 US cents per hour and zero existing instances. The provider's registered SSH key matched the Mac agent signing key. The off-instance export is a fresh owner-only directory on the Mac. The controller arms the deadline before the launch POST and accepts an early stop after export.

The scope is a directed Qwen3-32B Q4_K_M conversation and independent replay. Setup and infrastructure errors may be diagnosed on the same allocation. Preserve raw evidence, failures, and revisions. Report observed model behavior under the committed criteria. Broader scientific collection requires a separate decision.

## VM admission

Lambda marked the allocation active. The Mac authenticated the VM host key through the provider-supplied Jupyter endpoint. The inventory shows one RTX A6000, ECC enabled, 46,068 MiB, driver 580.105.08, with no attached filesystems. Model download and compilation started on the VM.

## First operator startup

The pinned build completed on the A6000. The downloaded Qwen model matched its published digest. The container's default entrypoint added its CUDA banner to the output of `cat /build/server.sha256`. Parsing that multi-line output produced an invalid binary pin. The operator stopped at asset validation before case creation, registry reservation or inference. The sealed failure, independent export check and replay diagnostic are under `preflight-01`.

The same-allocation recovery uses `--entrypoint cat` to extract image metadata, validates the binary against that checksum in the image, and preserves the original failure. The next invocation has a distinct identity, `cloud32b-dev-20261204-r2b`. The model, template, inference settings and acceptance criteria are unchanged.

## Runtime admission

On the second startup, the image's checksum record was extracted directly. Verification of the exact binary inside the image succeeded. An off-instance copy of the 77,434,104-byte executable independently hashed to `d3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c`. The operator verified the model and tool template, accepted the measured ECC configuration, identified the server process on the expected GPU, and observed 65/65 layers offloaded before dispatch. The clean package list, executable pin and device receipt are in `export/`.
