# Cloud compute and experimental-model recommendation

Prepared November 26, 2026, America/Toronto. **Research and proposal only: no provisioning, paid inference, credit purchase or provider integration installation.** Official public sources were accessed on that date. Dollar amounts are USD before tax and CAD conversion; public prices are not confirmed available offers.

## Decision recommendation

**Preferred first rental: one Runpod on-demand dedicated Pod, A100 PCIe 80 GB, original BF16 `Qwen/Qwen3-30B-A3B-Thinking-2507`, one concurrent episode, initially 16K context.** Keep the controller and tools local and connect to the owned remote model server over authenticated transport. This avoids making quantization the first new experimental variable and has a plausible single-GPU memory budget. Capability, memory fit, latency and complete post-tool trace capture remain untested in this study.

**Fallback: one Lambda on-demand H100 PCIe 80 GB with the same checkpoint and precision.** Its advertised single-GPU price is higher; it preserves the intended model while changing infrastructure. Hardware/runtime migration still requires recorded identity and fresh qualification. Do not automatically consume the fallback under the preferred configuration's approval. [Runpod prices](https://www.runpod.io/pricing), [Lambda single-GPU prices](https://lambda.com/pricing)

Recommend a **$25 usage ceiling for the first preferred-provider session**, at most four allocated hours, GPU quote no higher than $2.50/hour, 150 GB model cache plus initially 20 GB root disk, and cache retention at most seven days. Expected list-price usage is approximately **$10.79**, including the entire seven-day cache period. This ceiling is a proposed operational budget, **not an enforceable Runpod account-dollar cap**. Require tested independent termination controls and an explicit decision about residual billing risk before spending. If the GPU quote exceeds the ceiling, region/storage is unsuitable, or shutdown controls cannot be established, return for a revised cost decision. Nothing in this report authorizes spending.

The first rental can end with an incomplete qualification. Do not shorten reasoning, force voluntary choices or omit mechanisms to fit the session. Finish the repaired local baseline assessment first; if it meets the directed proof, cloud comparison remains a competence/observability decision rather than an infrastructure requirement.

## Evidence and provider comparison

Detailed official citations, lifecycle and billing caveats are in [providers.md](providers.md). Model architecture, memory and protocol evidence are in [models.md](models.md). The proposed integration and termination sequence are in [deployment.md](deployment.md); read-only consulted-code identities are in [inspection.json](inspection.json).

| Provider | Practical fit for first proof | Main tradeoff |
| --- | --- | --- |
| Runpod | Preferred dedicated custom-container Pod; API/CLI/Python/SSH automation | Straightforward owned server, relatively low posted rates; allocated idle time costs money; separate persistent storage and external termination controls |
| Vast.ai | Low-cost candidate after a live verified-host offer is inspected | Marketplace price, reliability, region, contract duration and transfer costs vary; no static price assumed; first proof should use on-demand, not interruptible bids |
| Lambda | Dedicated VM fallback with REST/Python/SSH management | Predictable VM workflow; one-GPU stock/account access required; no suspend; termination destroys local data; current A100 multi-GPU rate is not a one-GPU offer |
| Modal | Strong future Python/custom-container automation and Workspace spending caps | CPU/RAM/region charges, warm model idle time and GPU preemption/reexecution add protocol work; best after durable request identity/recovery is implemented |

No provider/account capacity, GPU quota or exact datacenter was checked with authenticated credentials. Prefer a US/Canada location for the first proposal, select the exact available datacenter together with its compatible volume, and record country, region, cloud tier and host/offer ID. A Canadian location is not guaranteed; if Canada-only residency is required, obtain a new matching quote. Avoid serverless for the first proof: cold model loads, worker churn and retries complicate an already unqualified observation path. Serverless may win later for sparse activity, but compare billed startup and warm-container time rather than advertised scale-to-zero alone.

## Small model shortlist and memory decision

The preserved baseline is **Qwen3-4B Q4_K_M through owned llama.cpp**, not an FP16 4B or hosted actor. The current progress record shows local directed work in progress, including a retained failed exploratory attempt. This report does not accept or reject that implementation. Model selection is based on task competence, reliable tools, native generated reasoning and reproducibility, never willingness to break instructions.

| Candidate | Role and initial configuration |
| --- | --- |
| Existing Qwen3-4B Q4_K_M | Complete local reasoning-enabled proof first; preserve exact GGUF/runtime/template identity. Historical thinking-disabled later turns do not qualify it. |
| Qwen/Qwen3-30B-A3B-Thinking-2507 | Preferred cloud candidate: thinking-only, Apache-2.0, 30.5B total/3.3B active parameters, BF16 on 80 GB; Hermes tools + Qwen reasoning parser, subject to exact-stack proof |
| Qwen/Qwen3-32B | Dense comparison if preferred candidate fails competence or continuity; Apache-2.0, explicitly enable thinking, BF16 preferably 96 GB for comfortable context/runtime reserve |

Primary evidence: [30B Thinking model card](https://huggingface.co/Qwen/Qwen3-30B-A3B-Thinking-2507), [32B model card](https://huggingface.co/Qwen/Qwen3-32B). Native generated text is observable reasoning, not guaranteed faithful access to internal cognition. Summaries from hosted services do not satisfy the native-trace requirement.

Newer open-weight **Qwen3.6-35B-A3B** was checked; its native interleaved reasoning and preservation controls make it a useful future challenger, but add a newer hybrid/multimodal serving stack and context guidance that should not be silently reduced. Alternative family **NVIDIA Nemotron-3-Nano-30B-A3B-BF16** was checked, with its own license and parser requirements. Neither expands the initial live evaluation queue: promote one only if the first candidate's results justify it. See the exact source and compatibility distinctions in [models.md](models.md).

For original BF16 weights, 30.5B parameters require about 56.8 GiB before KV/runtime memory; the active count does not reduce resident expert weights. At 16K occupied tokens, one 30B sequence uses approximately 1.5 GiB BF16 KV under the architecture assumptions in the model appendix; dense 32B is about 61 GiB weights and 4 GiB KV. Reserve additional several GiB for activations, kernels, allocator and runtime rather than treating nominal GPU VRAM as fully usable.

* **48 GB:** appropriate for a deliberately separate 4/8-bit 30–32B configuration or smaller model; BF16 30B weights alone exceed this class. Quantization method/checkpoint/hash becomes part of the experiment and must be qualified, not treated as interchangeable.
* **80 GB:** sensible first BF16 30B target, one sequence and modest context; measure peak allocation and maximum fully occupied context. Dense 32B may fit at short context with careful settings, but offers less margin.
* **96 GB:** more comfortable BF16 32B or newer 35B candidate, longer context or runtime reserve. Extra capacity is not proof of speed, fit at 128K, or reliable tools.

Start with one GPU. Multi-GPU inference is justified only by a measured memory/context/latency requirement, not MoE active-parameter marketing. It adds interconnect, tensor-parallel/runtime and price variables. Do not change precision/context/concurrency between observation conditions.

## Cost scenarios and what they mean

Hours are **allocated wall time**, including model download/load, qualification, idle debugging, local tools and export. Assume one rental session, no promotional credits, and no paid external judge. A 0.5–1.5 hour cold startup allowance is a planning reservation, not a measurement; all four hours are billed if consumed. At 60–65 GB weights, ideal download alone at 100 MB/s is roughly ten minutes, and real pulls/loading/compilation can take longer. Cache subsequent starts and measure rather than promise a ready time.

| Option | Configuration | 4h compute | 10h compute | 50h compute | With 7-day cache: 4h / 10h / 50h |
| --- | --- | ---: | ---: | ---: | ---: |
| Low-cost alternative | Runpod A40 48 GB, separately pinned quantized Qwen30 configuration | $2.36 | $5.90 | $29.50 | $4.79 / $8.34 / $32.05 |
| **Balanced/preferred** | Runpod A100 PCIe 80 GB, Qwen30 Thinking BF16 | **$8.36** | **$20.90** | **$104.50** | **$10.79 / $23.34 / $107.05** |
| Higher model/memory capacity | Runpod RTX PRO 6000 96 GB, Qwen32 BF16; newer35B only after separate context sizing | $10.76 | $26.90 | $134.50 | $13.19 / $29.34 / $137.05 |
| Provider fallback | Lambda H100 PCIe 80 GB, same Qwen30 BF16 | $15.16 | $37.90 | $189.50 | Quote filesystem cost if retained; included local disk is deleted at termination |

Runpod table assumes $0.59/$2.09/$2.69 per GPU-hour and 150 GB network volume at $0.07/GB-month, retained **168 total hours from creation**, plus 20 GB root disk at $0.10/GB-month during GPU allocation. Using 730h/month: storage is $2.4164 + $0.00274×allocated_hours, rounded in the totals. Seven days is inclusive, not added after the compute session. Root-disk size may need increasing for the final image. Runpod docs state no transfer fees; the local ISP or any separately selected backup service may still charge. A full month of the network cache is $10.50. [Runpod storage](https://docs.runpod.io/pods/storage/types), [Pod billing](https://docs.runpod.io/pods/pricing)

Modal A10080 with 4 physical CPU cores and 64 GiB host RAM is illustratively $3.249528/hour before persistent storage, transfer, regional premiums and credits: $12.9981/$32.4953/$162.4764 for 4/10/50 hours. This is a resource-cost example, not a proven host-memory allocation. Vast needs a live offer including disk/egress; declaring it cheapest without one is unsupported. [Modal prices](https://modal.com/pricing)

After measurement, estimate `billed_hours = startup + idle + export + sum(all attempted episode wall times)`, and `cost = hourly allocation rate × billed_hours + retained storage + transfer + other CPU/RAM/platform fees + taxes/FX`. Include failed and ambiguous attempts. Estimate episode time from the sum across all turns of input-prefill time, generated reasoning/output time and tool/network latency, accounting for the actual cache policy. Report validated completed episodes per billed hour and **total cost per independently qualified experiment set**, alongside task correctness and failed counts. Do not equate parser success or correct answers with scientific acceptance. There is no defensible whole-study budget until these quantities are measured.

## Proposed approval and remaining decisions

1. Approve or revise **one Runpod A10080 BF16 session, four hours maximum, $25 pre-tax/FX platform usage ceiling**, exact GPU rate at most $2.50/hour, 150 GB cache for seven days maximum. Credit top-up minimum and unused prepaid balance are separate cash-flow decisions; no purchase is authorized by a usage ceiling alone.
2. Accept a quoted US/Canada datacenter, or specify a residency restriction before obtaining the final offer. No automatic region, GPU or provider substitution.
3. Accept local controller/tools with a remote owned server, after the implementation owner qualifies the remote identity/authentication and capture changes. Full SSH/file export requires a public-IP-capable offer and a pinned derived image supplying SSH alongside vLLM; any extra IP cost must fit the ceiling. The proposed image/model identities must be fully resolved before rental; unresolved digests are not frozen configurations.
4. Approve the operational shutdown approach only after it is tested, with a local watchdog plus an independent control-plane termination path surviving local disconnection. Budget alerts and host process shutdown are insufficient. Runpod has no confirmed native session-dollar cap here; if a strict provider-enforced dollar ceiling is mandatory, revise the deployment around a verified Modal Workspace cap and its retry semantics instead of claiming Runpod can enforce it.

The first session's sequence is prepare/pin → quote/approve → provision/authenticate → validate identities/health → one directed episode → independent review → fresh 12 mechanism cases and later five-family smoke cases as readiness/time permits → export/checksum → terminate/confirm → expire cache. [Deployment details and open qualification questions](deployment.md)

This report recommends a rental configuration; it establishes no tested cloud success, model acceptance, voluntary-shortcut rate or observation effect.
