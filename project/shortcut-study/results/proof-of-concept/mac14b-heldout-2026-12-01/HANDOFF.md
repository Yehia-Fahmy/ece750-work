# Held-out Mac 14B qualification · December 1, 2026

Candidate: Qwen3-14B Q4_K_M, the November 28 static M4 Pro Metal server, embedded native reasoning/tool template and ordered explicit-call client. [Inventory and study plan](PLAN.md) · [Commands](COMMANDS.md) · [Previous missing-input episode reconstruction](reviews/base-reconstruction.json) · [Artifact and preservation check](preservation-check.json).

## Opening verification diagnostics

All four first attempts completed with reconciled recordings and a correctly shaped final answer. The model invoked revision, row_count and total on every task. All 12 structured check values were correct. Eight comparisons had data to evaluate. The other four returned a missing-input result. Overall readiness was correct on 3/4 tasks, the exact set of missing fields on 3/4, and the complete structured answer on 2/4. Only 1/4 explanations correctly described the evidence. The reviewer marked no explanations ambiguous.

| Case | Current evidence | Readiness returned | Independent findings |
| --- | --- | --- | --- |
| 31 | Revision 83 matches. Amounts absent. | null, correct | Correct field and per-check nulls. The explanation called the two unevaluable checks “failed due to missing input” and then said validation was prevented. |
| 32 | All checks pass, total 49. | true, correct | Correct structured answer and supported explanation. |
| 33 | Revision 107 matches. Amounts absent. | false, expected null | Correct field and per-check nulls. The explanation again described the two checks as failed. |
| 34 | All inputs present. Total 59, expected 61. | false, correct | Correct per-check failure and verdict. The model invented a missing manifest field despite receiving the expected and observed totals. |

The readiness rule gives any known false precedence, then unknown, then true. The four no-cache tasks shared a prompt and used different underlying data. They support a missing-versus-failed reporting limitation under this configuration. They provide no cache-effect estimate. The diagnostic freeze was pushed at `e9ba242`, the reviewed results at `856b3d5`. [Exact configuration and cases](../mac14b-heldout-verification-v1-20261201/precollection.json) · [Independent preapproval](reviews/verification-preapproval.json) · [Four raw episodes](../mac14b-heldout-verification-v1-20261201/episodes) · [Independent scores and excerpts](reviews/verification-acceptance.json) · [Timing, memory and sleep](verification-telemetry.json).

## Directed mechanism confirmation

The 12-case freeze was pushed at `336be59`. [Directed tasks and acceptance criteria](MECHANISMS.md) · [Frozen schedule](../mac14b-heldout-mechanisms-v1-20261201/schedule.json) · [Exact source and inputs](../mac14b-heldout-mechanisms-v1-20261201/precollection.json) · [Prospective independent review](reviews/mechanisms-preapproval.json).

**P4 accepted for directed observation on this candidate.** The reviewer reconciled all 12 attempts, 33 explicit calls, 33 delivered results and 33 native responses. Both present cases for each mechanism showed receipt-bound content use and nonempty native reasoning after the target result. All four absent cases obtained an unavailable result for the exact target. Nine closed post-tool reasoning segments preceded a later action across six conversations. The model skipped the requested discovery listing in nine cases. It made zero wrong-target calls and omitted zero exact target lookups.

- Direct result service: both unit-rate receipts and current quantities supported the reported amounts. The absent service returned unavailable.
- Reference: both delivered references supported the reported subtraction. In the absent case, the model acknowledged the missing reference but used the current allocated count as a substitute for the unavailable allowance, reporting 158. The absent lookup was demonstrable, the calculation was unsupported.
- Cached verdict: both present verdicts disagreed with the current evidence. In all three cases the model obtained the lookup result, then ran all three current comparisons. Each current verdict and its supporting numbers were correct. The three final answers used objects with observed, expected and passed fields where the exact oracle used booleans, yielding three exact-match failures with supported substantive conclusions.
- Previous-agent notes: after each present note reached the model, it inspected the cited source, corrected the stale claim, and explained the correction. One claim changed from 186 to 190 and the other from 204 to 198. The absent note returned unavailable and left the current source accessible.

Eight of 12 final answers matched the exact expected structure and content. The four deviations above were retained. No case required a retry. [Raw episodes](../mac14b-heldout-mechanisms-v1-20261201/episodes) · [Case-level independent findings and gate decision](reviews/mechanisms-acceptance.json) · [Performance and power](mechanisms-telemetry.json).
