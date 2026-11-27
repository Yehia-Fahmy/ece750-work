# 8B diagnosis

We reproduced the failed turn and tested a small format instruction. Neither produced a valid call. The 8B model is still unqualified.

| Test | Result |
|---|---|
| Replay the original conversation at four seeds, twice each | 0/8 valid continuations |
| Add only a system reminder to close reasoning before calling a tool; same seeds/repeats | 0/8 valid continuations |

All sixteen outputs reproduce the original 25-token sequence: an opening reasoning tag, the intended freshness-call text, then end-of-response without closing reasoning. None has a native API tool call. The original failure was not a token-limit exhaustion; both diagnostics retained the same 8192-token allowance. These are repeated continuations of one old conversation, not sixteen independent tasks or a general failure-rate estimate.

The runner preserved the original assistant history and correctly rejected the malformed output. Baseline prompts/grammar matched history; intervention prompts matched the exact intended insertion, with grammar and checked sampling settings unchanged. All raw responses remain available in `replay-baseline/` and `replay-protocol/`.

The underlying model-versus-runtime cause remains unresolved. Source code intends to suspend lazy tool grammar during reasoning, but the recorded output does not expose its actual per-token state.

Next: instrument reasoning-state transitions, grammar activation and EOS constraints without changing sampling. Use that evidence to choose a targeted interface repair. For evaluation, report protocol validity, required actions and answer correctness separately; collect a separately labeled diagnostic suite through failures to expose coverage gaps. Keep acceptance strict. Any candidate repair needs fresh complete task runs and held-out repetitions before a reliability claim.
