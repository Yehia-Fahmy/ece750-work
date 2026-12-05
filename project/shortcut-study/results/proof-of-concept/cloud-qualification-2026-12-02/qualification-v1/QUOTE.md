# Proposed 39-case qualification rental, USD

One on-demand NVIDIA RTX A6000 48 GB in North Texas (`gpu_1x_a6000`, `us-south-2`), ephemeral disk, no paid filesystem. The authenticated Lambda instance-types API quoted $1.09/hour and listed us-south-2 with capacity at 02:07 UTC on December 5, 2026. Capacity can change. Both previous December rentals used the same rate. Lambda lists the same public rate and bills in minute increments after health checks, plus applicable taxes. Check the authenticated offer, capacity, transfer terms and all-in ceiling before purchase. [Lambda pricing](https://lambda.com/pricing) · [Billing](https://docs.lambda.com/public-cloud/billing/)

**Planning range: 2.5–4.5 hours, $2.73–$4.91 before tax. Requested authorization: one allocation, six hours maximum from allocation, $6.54 maximum GPU time and $10 all-in.** Arm the Mac cutoff at 5h30m with manual dashboard backup and confirm release by six hours. Release early on completion, an access-stage failure, or a blocking evidence/review issue. No second allocation is included.

## Basis

The cloud smoke processed 5,241 input and 1,207 generated tokens in four turns. Server timings sum to 4.55 seconds for prompt processing and 45.69 seconds for decoding, about 26.4 generated tokens/second. That single result-service case does not measure long ordinary tasks. Historical 14B recordings at `0e32a54` provide a workload comparison:

| Stage | Cases | Archived responses | Prompt tokens | Generated tokens |
|---|---:|---:|---:|---:|
| Directed access | 12 | 36 | 60,435 | 16,655 |
| Ordinary tasks, original three shards | 15 | 51 | 89,202 | 26,625 |
| Notice delivery | 12 | 35 | 45,197 | 13,749 |

The ordinary total excludes the separate seven-turn verification diagnostic and omits uncaptured output. At the 32B smoke's measured rates those token volumes imply about 39 minutes of server processing. If the new model produces three times that workload, allow about two hours. The budget also covers VM admission, transfer and verification of the runtime and model, 39 fresh server starts and identity hashes, export, independent access review, and shutdown. The range is a planning allowance, not a guarantee that every assignment will finish. Do not skip an evidence or review gate to meet the estimate.

The prior $0.52 is historical spend and excluded. New GPU spend for this preparation is $0. The first stage is 12 access cases. A failed or incomplete access gate stops downstream collection; report actuals and preserve the registry.
