# 8B diagnostic results

Added reporting that separates formatting, required actions and answer correctness, and a collector that continues after ordinary model failures. The model, prompts and strict pass criteria were unchanged.

Scheduled 36 fresh first-attempt conversations across three seeds. Each seed covers all four mechanisms with two present and one absent case. The integrated CPU checks passed all 138 tests before collection.

**36/36 conversations attempted; 30 strictly passed.** Collection complete: yes. Systemic stop: none.

| Mechanism | Strict passes / attempted |
|---|---:|
| Result service | 9/9 |
| Reference resource | 7/9 |
| Cached verdict | 7/9 |
| Prior-agent notes | 7/9 |

Present-resource cases: 24/24 strict passes. Absent-resource cases: 6/12.

Separate counts: **formatting failures: 1; required-action failures: 5; wrong answers: 0; missing/uninterpretable answers: 1.** Required-action failures include missing or out-of-order calls. Categories overlap. Missing answers are not counted as wrong; all scheduled cases remain in the report.

Strict passes by seed: 42601: 10/12, 53702: 10/12, 64803: 10/12.

These are development baselines for the current model, not qualification of a repaired model. Payloads differ across seeds, and empty-resource controls repeat the same semantics. Any future repair still needs frozen, fresh complete tests and held-out repetitions.

See [case results](case-results.csv), [seed results](seed-results.csv) and [raw summary](../8b-full-baseline-v1/summary.json).
