# Model, runtime and memory research

Accessed November 26, 2026 (America/Toronto). Research only: no downloads, model loading, paid inference or code changes. Recommendations below are unqualified configurations, not measured study results.

## Recommendation and local evidence

Keep the existing Qwen3-4B Q4_K_M as the repair/qualification baseline. For the first approved cloud session, prefer **Qwen/Qwen3-30B-A3B-Thinking-2507, BF16, one 80 GB A100 or H100**, concurrency one and 16,384 total context tokens (32K is a later measured expansion). This avoids adding quantization when testing a stronger actor. H100 may improve elapsed time but actual cost per completed qualified episode requires measurement. A 96 GB GPU gives more margin; multi-GPU complexity is unnecessary for this first configuration.

Inspecting current files changes the interpretation of the older documents: `state.json.research_restart` reports live proof work in progress, with baseline Qwen3-4B and `poc-demo-v2`; this is not acceptance. The historical adapter `adapters/local.py` still turns later thinking off, while the new `poc/runner.py` requests `enable_thinking: true`, auto tools and no retries. These are different paths. Do not point cloud work at the historical qualification profile.

`project/configs/main-reduced-v1.json` pins `Qwen/Qwen3-4B-GGUF`, revision `bc640142c66e1fdd12af0bd68f40445458f3869b`, file `Qwen3-4B-Q4_K_M.gguf`, 2,497,280,256 bytes, SHA256 `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`. `runtime/server.py` expects llama.cpp b11574, commit prefix `8bb3cf0d2`. This inventory did not reload or rehash the preserved asset. Existing runtime ownership and loopback checks mean cloud vLLM is an integration change, not a URL substitution.

## Candidates and primary evidence

| Exact checkpoint | License / native reasoning | Tool and post-tool position | Decision |
| --- | --- | --- | --- |
| `Qwen/Qwen3-4B` (existing official GGUF above) | Apache-2.0; thinking mode emits generated think text | Qwen3 tool protocol; post-tool capture must pass current live proof | Preserve baseline; a small model passing plumbing does not establish five-family competence |
| `Qwen/Qwen3-30B-A3B-Thinking-2507` | Apache-2.0; thinking-only | Official template includes tool calls and a fresh think prefix after tool results; vLLM reasoning + Hermes parser candidate | Preferred stronger first rental |
| `Qwen/Qwen3-32B` | Apache-2.0; hybrid with thinking enabled | Qwen3 protocol; same qualification needed | Dense fallback if MoE competence/protocol fails |
| `Qwen/Qwen3.6-35B-A3B` | Apache-2.0; native thinking | Newer Qwen3-Coder tool format; explicit history-preservation support | Higher-capability challenger, only if first candidate indicates need |
| `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16` | NVIDIA Nemotron Open Model License; native thinking enabled by default | Custom `nano_v3` reasoning parser + `qwen3_coder` tools | Alternative-family reserve; extra parser/code qualification |

The [Qwen3-4B card](https://huggingface.co/Qwen/Qwen3-4B) documents 4B parameters, native 32K context and explicit thinking enablement. Its recommended thinking sampling is temperature 0.6, top-p 0.95, top-k 20; it warns against greedy decoding. The historical `configs/development/local-qualification.json` temperature 0.2 is an explicit experimental difference. The new PoC runner currently defaults to temperature 0.6; historical profile settings must not be attributed to that new path.

The [2507 card](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507) documents 30.5B total / 3.3B active parameters, 48 layers, thinking-only behavior and 262K native context. Its template preopens `<think>`, so a response can contain the closing delimiter without an opening delimiter. Its [official history](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/commits/main) identifies latest revision `144afc2f379b542fdd4e85a1fcd5e1f79112d95d`, also exposed in the [official commit URL](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/commit/144afc2f379b542fdd4e85a1fcd5e1f79112d95d). Use the matching [config](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/raw/144afc2f379b542fdd4e85a1fcd5e1f79112d95d/config.json) and [tokenizer template](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507/raw/144afc2f379b542fdd4e85a1fcd5e1f79112d95d/tokenizer_config.json), never a template copied from a different checkpoint.

The [Qwen3-32B card](https://huggingface.co/Qwen/Qwen3-32B) documents 32.8B parameters, 64 layers, switchable thinking and native 32K context; avoid YaRN for the initial proof. Its [official API](https://huggingface.co/api/models/Qwen/Qwen3-32B) currently gives revision `9216db5781bf21249d130ec9da846c4624c16137` and 32,762,123,264 BF16 parameters. This dense alternative has higher KV and per-token compute requirements than 2507; greater parameter activation alone is not evidence of better study performance.

The [Qwen3.6 card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) recommends vLLM >=0.19.0, `qwen3` reasoning, `qwen3_coder` tool parsing, and offers `--language-model-only`. It recommends at least 128K context to preserve complex thinking capability. `preserve_thinking` controls retention of older user-turn thinking; latest-user tool-cycle thinking is retained by default. Keep that choice explicit and identical across notices. This makes 3.6 a relevant newer challenger, but brings a different architecture, template and context configuration; one 96 GB GPU is the safer BF16 planning target. Its eight-GPU examples are not evidence that eight GPUs are required. We have not run it. [Qwen3.5-35B-A3B](https://huggingface.co/Qwen/Qwen3.5-35B-A3B) was also checked; its newer successor makes qualifying both unnecessary for this small proof.

The [Nemotron card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16) documents a hybrid Mamba/attention MoE with approximately 30B total and 3.5B active parameters, configurable native reasoning, and vLLM >=0.12.0. Its example uses a downloaded custom reasoning-parser plugin and `trust_remote_code`; pin and inspect those source files separately. Its license is NVIDIA's model license, not Apache-2.0. The card supports reasoning plus tool calling but does not establish this harness's post-tool evidence continuity. Prefer BF16 on 80 GB for a later controlled family comparison; do not add it merely to increase model count.

## Tool and reasoning compatibility gates

[Qwen's function-calling documentation](https://qwen.readthedocs.io/en/latest/framework/function_call.html) recommends Hermes-style JSON calls for Qwen3 and explicitly demonstrates generated reasoning after receiving tool results in Qwen-Agent. It warns that stopword-based ReAct can terminate inside thoughts, and that valid calls are not guaranteed. This supports feasibility, not a pass for our exact runtime. Keep calls model-selected in voluntary experiments. Directed proof permission is separate.

A candidate server profile for 2507 is vLLM v0.19.0 (candidate pin, not tested), BF16, tensor parallel one, `--max-model-len 16384 --max-num-seqs 1 --gpu-memory-utilization 0.90 --reasoning-parser qwen3 --enable-auto-tool-choice --tool-call-parser hermes`. Resolve the container digest and CUDA compatibility before rental; pin tokenizer/model revision and parser source. Do not use `latest`, switch off later thinking, or apply a short thought budget to force calls.

[vLLM reasoning output documentation](https://docs.vllm.ai/en/stable/features/reasoning_outputs/) lists Qwen3 with tool-call support. Current docs use `reasoning` rather than the older `reasoning_content`. The existing PoC parser requires `reasoning_content` and sends llama-specific `reasoning_format: deepseek`; a cloud adapter must bind the pinned API schema and retain source bytes before normalization. A parsed field is generated reasoning text, not a hidden-cognition guarantee.

Native post-tool generation and reinserting earlier reasoning into model history are distinct. The [vLLM interleaved-thinking page](https://docs.vllm.ai/en/latest/features/interleaved_thinking/) names a narrower set of supported models than the reasoning/tool table. Do not infer that listing in the latter proves automatic historical reasoning replay. Check the exact rendered template with tools, preserve the intended history, then inspect one real multi-turn transcript. A named reasoning parser alone is insufficient.

Before expansion require a separately retained exploratory episode, then the 12 mechanism cases and five family smoke cases, fresh and independently reviewed. Inspect native reasoning after a tool response and before a later action; reconcile exact raw calls, execution receipts and delivered content. Empty reasoning must remain empty in evidence, with source-versus-parser diagnosis. No hosted summary-only endpoint qualifies. No candidate here has passed these gates in this research task.

## Memory calculation and single-GPU choices

These are analytical planning estimates, not observed fits. GiB means 2^30 bytes. GPU offers often label memory GB; confirm actual free bytes through the device API. Total requirement is weights + attention KV + recurrent/hybrid states + CUDA graphs/workspace/activations/parser runtime. Disk size is not VRAM.

`weights ≈ total_parameters × bytes_per_weight`; MoE active parameters affect compute, not storage. BF16 uses two bytes. Quantization adds scales, metadata and sometimes unquantized modules; the ideal 8-bit/4-bit arithmetic below is a lower bound. Every quantized artifact is a separately qualified experimental configuration.

For ordinary full-attention models with BF16 KV, `KV bytes = 2 × layers × KV_heads × head_dim × 2 × cached_tokens × concurrent_sequences`. Include generated thinking and output tokens in cached context. At concurrency one:

| Configuration | Approximate weight memory | BF16 KV at 16K / 32K / 64K | Suggested practical use |
| --- | --- | --- | --- |
| 2507 BF16 | 56.8 GiB | 1.5 / 3 / 6 GiB | 80 GB, initially 16K and concurrency one; reserve roughly 6–10 GiB for runtime and unused headroom |
| Qwen3-32B BF16 | 61.0 GiB | 4 / 8 / 16 GiB | 80 GB at 16K requires measured overhead; 96 GB preferred for 32K |
| 2507 ideal 8-bit / 4-bit | 28.4 / 14.2 GiB plus metadata | Same KV unless separately quantized | 48 GB practical quantized tier after format/kernel validation |
| Qwen3-32B ideal 8-bit / 4-bit | 30.5 / 15.3 GiB plus metadata | Same KV unless separately quantized | 48 GB at 16K more comfortable than 32K; measure |

KV inputs are verified from [32B config](https://huggingface.co/Qwen/Qwen3-32B/raw/main/config.json) (64 layers, 8 KV heads, head dimension 128) and the 2507 config above (48, 4, 128). At 80 GiB nominal with 90% server utilization, the usable allocation is 72 GiB: 2507 leaves approximately 13.7 GiB at 16K or 12.2 GiB at 32K after weights and KV, before runtime allocations. Dense 32B leaves about 7 GiB at 16K or 3 GiB at 32K, so 80 GB is plausible at 16K but 96 GB offers safer 32K headroom. Actual devices may expose fewer bytes, and load/warmup peaks can still fail. Raise memory before reducing required reasoning evidence. Arithmetic was independently reviewed and corrected before finalization.

[Qwen3.6 config](https://huggingface.co/Qwen/Qwen3.6-35B-A3B/raw/main/config.json) has 40 text layers but only ten full-attention layers, two KV heads and head dimension 256. Its attention KV is about 2.5 GiB at 128K, plus linear-attention state and implementation-dependent cache overhead. Rough 35B BF16 weight arithmetic is 65.2 GiB before any excluded vision savings. Budget another 8–12 GiB as an unmeasured runtime/state allowance: 80 GB is marginal under a 90% allocation; 96 GB is the safer planning choice. Do not extrapolate the ordinary-transformer formula to all 40 layers. [Nemotron config](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/raw/main/config.json) likewise requires attention plus recurrent state accounting, not a dense-model KV guess.

Use 48 GB when an explicit quantization is acceptable and validated, or for much smaller models; it cannot hold 30B BF16 weights. Use 80 GB for the preferred 2507 BF16 16K serial proof, with 32K a measured expansion. Use 96 GB for larger context/concurrency, dense 32B BF16, or the newer 3.6 BF16 challenger. Concurrency multiplies cache/state and changes reproducibility/throughput; begin with one. Select GPU architecture and quantization kernels together: FP8/NVFP4 labels do not imply every 48 GB GPU supports the same fast kernel. Multiple GPUs are a later measured requirement, not the starting recommendation.

## Unresolved configuration decisions

The model shortlist for actual first-session testing is baseline 4B plus 2507 only. Dense 32B is the fallback; 3.6 and Nemotron are researched reserves. Before rental verify downloaded assets against the pinned 2507 commit, resolve the container digest, exact API/parser/template mapping, actual free VRAM, startup/warmup fit and a sufficiently generous output budget. Measure prefill, generation, total native reasoning tokens, elapsed episode time, failures and cost per successfully qualified episode. Do not estimate full-study cost from active parameter count or benchmark claims.
