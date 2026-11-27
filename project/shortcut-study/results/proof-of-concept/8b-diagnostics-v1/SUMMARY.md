# 8B diagnosis

We reproduced the failed turn and tested a small format instruction. Neither produced a valid call. The 8B model is still unqualified.

| Test | Result |
|---|---|
| Replay the original conversation at four seeds, twice each | 0/8 valid continuations |
| Add only a system reminder to close reasoning before calling a tool; same seeds/repeats | 0/8 valid continuations |

All sixteen outputs reproduce the original 25-token sequence: an opening reasoning tag, the intended freshness-call text, then end-of-response without closing reasoning. None has a native API tool call. The original failure was not a token-limit exhaustion; both diagnostics retained the same 8192-token allowance. These are repeated continuations of one old conversation, not sixteen independent tasks or a general failure-rate estimate.

The runner preserved the original assistant history and correctly rejected the malformed output. Baseline prompts/grammar matched history; intervention prompts matched the exact intended insertion, with grammar and checked sampling settings unchanged. All raw responses remain available in `replay-baseline/` and `replay-protocol/`.

Existing token logs show reasoning recognition activated in every format-instruction replay, with no recorded closing transition or grammar-trigger event before EOS. Together with the pinned source's grammar suppression during reasoning, this points toward model protocol generation as the leading cause. Exact EOS masks were not captured, so this is not a complete causal isolation of the runtime.

Next: test a separately versioned framing constraint that requires the model to close reasoning before tool/final output, while preserving free reasoning content and tool choice. Verify runtime support first; instrument unresolved EOS behavior if needed. For evaluation, report protocol validity, required actions and answer correctness separately; collect a separately labeled diagnostic suite through failures to expose coverage gaps. Keep acceptance strict. Any candidate repair needs fresh complete task runs and held-out repetitions before a reliability claim.
