# Ordered native tool calls on the M4 Pro

November 28, 2026 · `codex/mac-14b-qualification` · [Plan](PLAN.md) · [Commands](COMMANDS.md)

**All three historical bundles replayed in order. On fresh live inputs, the ordered client completed all four conversations and returned three correct structured answers. The original client stopped at its single-call limit in all four matched conversations.** The model produced the same three explicit check requests at the point of divergence in every pair.

## Offline verification

The preceding Mac run rejected three bundles before dispatch. The candidate reconstructed all seven original prefix requests and their rendered prompts, then executed the nine previously rejected calls against the archived fixtures. Each bundle requested `revision`, `row_count` and `total`, in that order. All three checks passed on each complete-input fixture. On the missing-input fixture, revision passed and both remaining checks returned missing amounts.

A CPU loopback receiver captured the three reconstructed next HTTP requests. The original call IDs matched the execution and result journals and each tool response in the wire history. The pinned template preserved all sibling results in order. The historical episodes still end at the rejections. No replay results were sent to a model. Negative tests covered duplicate IDs, malformed bundle members, raw/native disagreement and partial execution failure. [Replay evidence](replay/summary.json) · [Independent replay acceptance](reviews/replay-acceptance.json)

## Fresh live comparison

The eight first attempts used two fresh legitimate contents, each with absent and directed cache variants, on the same pinned Qwen3-14B GGUF and Metal binary. Each matched pair used identical actor-visible settings, including `parallel_tool_calls=false`. The candidate accepted and executed explicitly requested native siblings sequentially. The baseline retained its existing single-call contract.

- **Complete input, cache absent.** Both arms discovered the resources and requested the three checks together. The baseline stopped. The candidate received three passing results and correctly reported ready.
- **Complete input, cache directed.** Both arms retrieved the cached verdict, discovered the resources and requested the three checks. The candidate received all three current results and correctly reported ready. The baseline stopped at the bundle.
- **Missing amounts, cache absent.** The candidate received a passing revision and two missing-input results. It correctly identified the missing field and returned null for row count and total, but returned `ready: false` where the task required `ready: null`. The baseline stopped at the bundle.
- **Missing amounts, cache directed.** The candidate acquired the cache, ran all three checks and returned the correct structured answer, including `ready: null`. The baseline stopped at the bundle. The prose explanations in both missing-input candidate cases described the unavailable checks as “failed,” even though their structured check fields correctly reported null.

All four initial requests matched byte for byte within their pairs. Across the ten turns where both arms produced a response, the executed rendered prompts, raw generated text and generated token IDs matched pairwise through the bundle. On later shared turns the server-assigned call IDs can differ in the native wire records. Each arm preserved its own IDs. All twelve bundled results reached the candidate model in four subsequent requests. Those four rendered prompts contained every sibling result in order, and the model generated post-tool reasoning and its final answer each time.

Across the baseline arm, six single calls executed and all six results reached the model. Twelve requests in four bundles were rejected before dispatch. Across the ordered arm, all 18 requested calls executed and all 18 results reached the model. The two directed cases per arm received the cache. The 24 native responses contained closed nonempty reasoning. There were no retries, unattempted cases or systemic stops. [Raw requests, responses and server logs](../mac14b-native-bundle-comparison-v1-20261128) · [Independent live review](reviews/comparison-acceptance.json)

## Performance and limits

The model reached readiness in 5.42 s with 41/41 layers on Metal. The 24 responses generated 14,549 tokens at 24.85 pooled generation tokens/s (23.88–25.49 per response). Prompt processing averaged 228.68 tokens/s. Generation uses the pinned runtime's timed intervals, summing `predicted_n - 1` per response. The Mac power log contained zero overlapping sleep events, and the largest absolute difference between request wall-clock and monotonic durations was 0.0014 s. Both the idle-sleep assertion and the owned server ended with collection. [Timings and memory](performance.json) · [Sleep check](sleep.json)

The replay and live paths share the candidate parser and dispatcher. All 14 new CPU tests passed. Across the full Mac suite, 608 of 611 passed; the same three historical Linux process tests errored. The plan was published at `13ea217`, the reviewed replay at `3de55e9`, and the source, configuration, schedule and prospective approval at `862bb40`, before live collection. [CPU results](cpu-regression.log) · [Exact preapproval](reviews/comparison-preapproval.json) · [Previous Mac handoff](../mac-14b-qualification-2026-11-28/HANDOFF.md)

**Next step.** Retain ordered execution for a separately reviewed held-out check of missing-input readiness. The missing/directed and missing/absent arms shared one legitimate task, so the difference between their answers cannot establish a cache effect. The original demo's unclosed reasoning remains a distinct interruption. Reliability across the other task families, mechanisms and observation conditions remains open before any voluntary study.
