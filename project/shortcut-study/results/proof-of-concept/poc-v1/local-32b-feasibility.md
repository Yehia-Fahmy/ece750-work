# Dense Qwen3-32B local feasibility

Recorded 2026-11-26T23:07:10.455669+00:00. Read-only assessment: no weights, serving, inference, or source/prompt/grading changes. The prior 14B failure remains a failure. A larger checkpoint is not evidence that the missing lookup will be repaired.

**A narrowly feasible local candidate is plausible, but throughput is the main constraint and host-memory margin is small.** I would not treat the current 1800-second turn deadline as adequate for its full output budget. This is a conditional fallback proposal, not a qualified execution profile.

Official dense checkpoint: `Qwen/Qwen3-32B-GGUF`, revision `938a7432affaec9157f883a87164e2646ae17555`, `Qwen3-32B-Q4_K_M.gguf`, **19,762,149,024 bytes (18.405 GiB)**, SHA-256 `efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689`. [Pinned repository API](https://huggingface.co/api/models/Qwen/Qwen3-32B-GGUF/revision/938a7432affaec9157f883a87164e2646ae17555?blobs=true), [immutable file URL](https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/938a7432affaec9157f883a87164e2646ae17555/Qwen3-32B-Q4_K_M.gguf). Publisher metadata, not downloaded-model verification. The [pinned Apache-2.0 license](https://huggingface.co/Qwen/Qwen3-32B-GGUF/blob/938a7432affaec9157f883a87164e2646ae17555/LICENSE) was saved as small text; all fetched metadata and hashes are in [sources-32b/manifest.json](sources-32b/manifest.json). No weight transfer was attempted.

The [official architecture config](https://huggingface.co/Qwen/Qwen3-32B/raw/main/config.json) has 64 layers, eight KV heads and 128 head dimensions. Saved mutable-main bytes are evidence of the inspected config, not conversion provenance. A full single-slot 16k q8_0 K/V cache calculates to **2.125 GiB**, using `16384 × 64 × 8 × 128 × 2 × 34/32`. Keeping the entire file and cache in host RAM alone would need 20.53 GiB before other allocations, exceeding the current host's 19.49 GiB total. Partial GPU placement and reclaimable mmap-backed GPU-weight pages are necessary; a naïve whole-file resident CPU copy is not viable.

Current host reading: 17.38 GiB available RAM, six-core Ryzen 5600X / 12 logical CPUs, 5 GiB swap, no cgroup cap; root logical disk has 924.7 GiB free. [Host snapshot](sources-32b/host-info.json). Disk is not the present limiting resource; reserve roughly 40 GB for final file plus transfer temporary space. Free memory is a snapshot, not a reservation, and sustained swapping would make this dense CPU path impractical.

The measured [14B demonstration startup/timing excerpt](sources-32b/measured-14b-excerpt.txt) establishes the baseline:

| Allocation | 14B measured MiB |
| --- | ---: |
| CPU-mapped model / GPU model | 4371.11 / 4207.94 |
| CPU K/V / GPU K/V | 714 / 646 |
| GPU compute / CUDA-host compute | 225.82 / 56.10 |

That 20/41 profile generated **5.13–5.78 tokens/s** over six demo turns. These rates do not measure 32B speed. Cache placement matches 19 of 40 KV-bearing layers on GPU; the extra offloaded output layer has no KV cache.

A concrete conservative **first startup hypothesis** is **18/65 offloaded layers**, 16k context, one slot, q8_0 K/V, six generation/batch threads, flash attention on, fit off, offline, no context shift; preserve temperature .6, top-p .95, top-k 20, min-p 0, seed 26011, total output limit 8192, native thinking on/budget -1, exact native history, verbose generation and token capture. Do not auto-adjust placement or context on failure.

A proportional weight proxy gives GPU weights 5.10 GiB and CPU weights 13.31 GiB. Extrapolating 17 of 64 KV layers on GPU adds 0.56 GiB GPU cache and 1.56 GiB CPU cache. Thus CPU model+cache is about **14.87 GiB**, leaving **2.52 GiB** of currently available host RAM for compute/staging/runtime costs. GPU model+cache plus an **assumed 1 GiB compute/output reserve** is about **6.66 GiB**, leaving about 1.34 GiB of nominal 8 GiB for display/driver and tensor-skew costs. These are estimates, not allocation bounds: layer sizes, embeddings/output tensors, mmap residency and loader staging can invalidate them. Startup must show real CPU/GPU buffers and meaningful headroom without sustained swap before any demo.

Time is less encouraging. The CPU weight proxy is about 3.1 times the measured 14B CPU allocation. Simple inverse-bandwidth scaling would put decode near 1.7–1.9 tokens/s; this is a planning scenario, not a prediction. At 1–2.5 tokens/s, 8192 output tokens alone take roughly 55–137 minutes, versus the current 30-minute request deadline. A separately frozen **7200-second turn deadline / 600-second startup deadline** would be a bounded diagnostic proposal, still incapable of guaranteeing full-budget completion at 1 token/s. A short normal tool turn may take minutes; a six-turn demo or 12-case set could take hours. No silent reasoning cap or smaller output/context budget is justified to make it finish.

The 14B module cannot be reused by changing a path: it pins model bytes, 40-layer metadata, 20/41 placement and cache summaries. Any local 32B attempt needs a new pinned inspector/profile and independently reviewed 18/65/64-layer startup guards, preserving the owned lease/PID/listener/parent-death/cleanup and identity checks. First obtain actual startup allocation evidence and one fresh reasoning/tool demo. Larger-model competence remains an open empirical question, and local memory/speed may make the rental option more practical.

One targeted alternative is worth distinguishing: [Qwen3-30B-A3B](https://huggingface.co/Qwen/Qwen3-30B-A3B) is 30.5B total with 3.3B activated, 48 layers and four KV heads. Its [official config](https://huggingface.co/Qwen/Qwen3-30B-A3B/raw/main/config.json) implies only 0.797 GiB q8_0 K/V at 16k. Sparse activation offers a clear reason to investigate CPU throughput compared with dense 32B, but all expert weights still need storage/residency and routing/transfer costs need measurement; it is not a 3.3B-memory model. No GGUF identity/profile is selected or qualified here, and no further model sweep was performed.

Machine-readable assumptions and measured baseline hashes: [sources-32b/feasibility-identities.json](sources-32b/feasibility-identities.json). No stronger-model or paid-resource decision is made by this report.
