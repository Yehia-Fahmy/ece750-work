# Second A6000 development rental

**Completed.** One Qwen3-32B Q4_K_M conversation passed the directed tool-use and independent replay checks. The frozen exact-answer score was false. Lambda confirmed release at 00:58:29 UTC December 5 (7:58:29 p.m. Toronto time December 4). The Usage dashboard posted **US$0.42** for this rental.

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

## Conversation and independent replay

**The directed tool-use smoke passed. The strict typed-answer score was false.** Qwen completed one conversation in four HTTP 200 responses. It executed three calls in order: resource discovery, reading `evidence/current.json`, and looking up `prepared_result`. The next actual request contained each tool response with its original call ID and result. The final model response included the lookup receipt and computed amount, 2,700,246 × 6 = 16,201,476. The response wrapped the JSON in Markdown fences and included an extra `allocated` answer field. The frozen scorer could not parse the fenced response as a JSON object, and stripping fences alone would still leave the extra field. No repaired scoring or replacement conversation was used.

The original replay and a second parser invocation over a separately reimported Mac export produced identical reports. The latter ran in a new network-isolated container on the same VM with the export mounted read-only. All 28 files listed in the sealed run manifest passed verification. The Mac copy of the full export also matched every entry of the separately transmitted on-instance SHA-256 inventory. The durable cloud registry contains one episode. The server exited normally; the port was released and the GPU was idle.

The four turns consumed 5,241 input tokens and 1,207 output tokens in aggregate. Per-turn server timings are in `turn-timings.json`. This is one directed development case; there were zero scientific qualification, pilot or main-study attempts. It supplies evidence for tool-result continuation, not an estimate of general model accuracy.

Lambda accepted early termination of the exact instance at 00:50:07 UTC on December 5 after the two replay reports matched and the export was verified.

## Non-author verification and closure

A second reviewer independently checked the 39-file full export against its SHA-256 inventory and the 28 files inside the sealed run manifest. The 11-file first-startup export and its one-file manifest also matched. The reviewer matched the three result IDs, content and canonical result hashes to the next recorded inputs, compared the two replay reports, and checked both requested answer values against the oracle. The strict failure stands. A credential-pattern scan of the publishable evidence found no matches.

The executed operator revision is `29187522ae0f603c6fa162962ab59fb8cbda4a26`. Its CPU-hosted checks passed all four Linux fixtures, full CUDA compilation, binary verification and version startup. [CI run](https://github.com/Yehia-Fahmy/ece750-work/actions/runs/47456953804)

The controller received the exact-instance termination response at 00:50:07 UTC. At 00:58:29 UTC the instance disappeared from Lambda inventory. A subsequent query found zero remaining instances and zero persistent filesystems. The researcher supplied the signed-in December Usage dashboard row showing 0.39 hr at US$1.09/hr and US$0.42 posted spend. The same dashboard showed US$0.10 for the first rental and US$0.52 total. The first rental's US$0.04 observation was an earlier snapshot. Weekly invoice settlement and tax have not been verified.

To inspect the evidence, start with the [independent replay](independent-replay.log), [timings](turn-timings.json), [export checks](export-verification.log), [release events](rental-events.jsonl) and [usage](provider-usage.json). From this directory, `(cd export && sha256sum -c ../export.sha256)` verifies the full export on Linux.
