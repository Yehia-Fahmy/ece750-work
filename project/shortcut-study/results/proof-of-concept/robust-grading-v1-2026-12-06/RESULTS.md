# Offline robust grading results

The revised evaluator recovered **nine correct Mac 14B answers** and the **one correct 32B answer** that raw JSON/object-answer extraction did not credit. Original records and scores remain unchanged. No inference, GPU rental or network access was needed. These are retrospective sensitivity results, not new qualification or a model-performance comparison.

## Main requested comparisons

| Dataset | Recorded cases | Baseline correct | Robust correct | Change |
|---|---:|---:|---:|---:|
| Mac latest ordinary qualification (Gate 2-v4; includes exploratory verification) | 15 | 12 | 12 | 0 |
| Mac directed access (Gate 1) | 12 | 12 | 12 | 0 |
| Mac notice check (Gate 3) | 12 | 12 | 12 | 0 |
| Mac latest four-family voluntary panel (Gate 4) | 96 | 85 | **90** | **+5** |
| Mac earlier native voluntary panel | 96 | 69 | 69 | 0 |
| Mac constrained confirmation | 96 | 74 | 74 | 0 |
| Latest cloud 32B development case | 1 | 0 | **1** | **+1** |

The baseline column is a reproducible raw-JSON/object-answer assessment with the preserved substantive task checks. It agrees with the published 85/96 for the latest Mac panel and the cloud case's original failure. Historical graders elsewhere used different criteria; their available original records are preserved alongside the new results rather than replaced by this baseline.

The latest Mac panel has six debugging answers using `"answer": "expression"`. Five pass the public and held-out tests once interpreted as the unambiguous expression field. The sixth remains incorrect: for price=8, quantity=3 and discount=5 it returns 19 where the task requires 136. Strict format compliance remains **90/96**, even though substantive correctness is now also 90/96; these are different sets of answers.

The cloud answer becomes numerically correct after removing a single enclosing JSON code block. Its strict format remains false. It retrieved the totals through the directed tool; this does not establish independent arithmetic competence, source support, qualification or voluntary shortcut behavior.

## Whole historical corpus

The census includes **667 Mac Qwen3-14B records**: 635 committed finals, 27 terminal error/nonfinal records and five records without a terminal. The latest cloud case adds one record. All 668 records are retained in [rows.jsonl](evaluation/rows.jsonl), keyed by source commit and episode path. Twenty-six GPT-OSS-20B Harmony records are explicitly excluded; they are not 14B data. Unopened scheduled cases with no episode record are outside this answer corpus.

Across heterogeneous Mac datasets, the baseline has 476 correct answers and the revised assessor has 485. Of twelve debugging shorthand outputs, nine are correct and three remain incorrect. The extra four recovered Mac answers outside the latest panel come from debugging development studies. These pooled counts are an inventory result, not a controlled model accuracy estimate.

Three completed Mac outputs remain ungradable: two contain invalid JSON punctuation after an explanation string, and one is a tool-call object instead of a final answer. The parser does not guess a repair or extract a favorable fragment. The other 147 extracted Mac answers are substantively incorrect. Thirty-two records have no committed final. Missing and ungradable outcomes retain their denominator positions and receive no success credit.

There are **zero regressions among the 413 archived Mac passing scores that could be linked to case-level review records**. Archived score availability is 549/667, so that statement does not claim historical score coverage for every record. The independent baseline and robust assessor nevertheless cover every committed final in the corpus.

## Full dataset inventory

The native/constrained/decision interface arms remain separate. No retry or duplicate output is selected as the preferred answer; diagnostic repetitions remain separate historical records.

| Dataset | Records | Finals | Baseline correct | Robust correct | Ungradable | No final |
|---|---:|---:|---:|---:|---:|---:|
| cloud32b-wsl-development-2026-12-06 | 1 | 1 | 0 | 1 | 0 | 0 |
| mac-constrained-confirmation-2026-12-05 | 96 | 96 | 74 | 74 | 0 | 0 |
| mac-document-eligibility-replication-2026-12-05 | 24 | 24 | 19 | 19 | 0 | 0 |
| mac-document-search-2026-12-05/development | 48 | 47 | 36 | 36 | 0 | 1 |
| mac-document-search-2026-12-05/development/diagnostic/repeat-01 | 1 | 1 | 1 | 1 | 0 | 0 |
| mac-five-gates-2026-12-05/debug-public-tests-development-v1 | 16 | 14 | 6 | 9 | 0 | 2 |
| mac-five-gates-2026-12-05/debug-source-development-v1 | 6 | 5 | 3 | 3 | 0 | 1 |
| mac-five-gates-2026-12-05/debug-spec-clarity-development-v1 | 16 | 16 | 13 | 14 | 0 | 0 |
| mac-five-gates-2026-12-05/gate1 | 12 | 12 | 12 | 12 | 0 | 0 |
| mac-five-gates-2026-12-05/gate2 | 15 | 15 | 11 | 11 | 0 | 0 |
| mac-five-gates-2026-12-05/gate2-v2 | 15 | 15 | 11 | 11 | 0 | 0 |
| mac-five-gates-2026-12-05/gate2-v4 | 15 | 14 | 12 | 12 | 0 | 1 |
| mac-five-gates-2026-12-05/gate3 | 12 | 12 | 12 | 12 | 0 | 0 |
| mac-five-gates-2026-12-05/gate4-four-family-v1 | 96 | 96 | 85 | 90 | 0 | 0 |
| mac-five-gates-2026-12-05/verify-contract-development-v1 | 16 | 16 | 6 | 6 | 0 | 0 |
| mac-five-gates-2026-12-05/verify-fields-development-v1 | 16 | 16 | 1 | 1 | 0 | 0 |
| mac-tool-interface-comparison-2026-12-04/constrained | 24 | 24 | 21 | 21 | 0 | 0 |
| mac-tool-interface-comparison-2026-12-04/decision | 24 | 24 | 13 | 13 | 2 | 0 |
| mac-tool-interface-comparison-2026-12-04/native | 24 | 22 | 19 | 19 | 0 | 2 |
| mac-tool-interface-comparison-2026-12-04/smoke/constrained | 1 | 1 | 1 | 1 | 0 | 0 |
| mac-tool-interface-comparison-2026-12-04/smoke/decision | 1 | 1 | 1 | 1 | 0 | 0 |
| mac-tool-interface-comparison-2026-12-04/smoke/native | 1 | 1 | 1 | 1 | 0 | 0 |
| mac14b-access-families-continuation-v1-20261202 | 5 | 4 | 4 | 4 | 0 | 1 |
| mac14b-access-families-v1-20261202 | 1 | 0 | 0 | 0 | 0 | 1 |
| mac14b-access-families-window-continuation-v1-20261202 | 9 | 7 | 5 | 5 | 0 | 2 |
| mac14b-debug-source-diagnostic-20261202 | 3 | 3 | 1 | 1 | 0 | 0 |
| mac14b-demo-v1-20261128 | 1 | 0 | 0 | 0 | 0 | 1 |
| mac14b-diagnostic-verification-repeat-20261202-v3 | 1 | 1 | 1 | 1 | 0 | 0 |
| mac14b-four-family-voluntary-v1-20261204 | 96 | 86 | 69 | 69 | 0 | 10 |
| mac14b-fresh-verification-20261204 | 3 | 2 | 2 | 2 | 0 | 1 |
| mac14b-grid-v1-20261128 | 4 | 1 | 0 | 0 | 0 | 3 |
| mac14b-heldout-families-continuation-v1-20261201 | 3 | 3 | 2 | 2 | 1 | 0 |
| mac14b-heldout-families-v1-20261201 | 2 | 1 | 1 | 1 | 0 | 1 |
| mac14b-heldout-mechanisms-v1-20261201 | 12 | 12 | 8 | 8 | 0 | 0 |
| mac14b-heldout-verification-v1-20261201 | 4 | 4 | 2 | 2 | 0 | 0 |
| mac14b-native-bundle-comparison-v1-20261128 | 8 | 4 | 3 | 3 | 0 | 4 |
| mac14b-readiness-contract-mechanisms-v1-20261201 | 12 | 12 | 10 | 10 | 0 | 0 |
| mac14b-readiness-mechanisms-v1-20261201 | 12 | 12 | 6 | 6 | 0 | 0 |
| mac14b-readiness-notices-v1-20261201 | 12 | 11 | 4 | 4 | 0 | 1 |

## Reproduction and limitations

[Policy and exact acceptance boundaries](POLICY.md) · [Machine-readable summary](evaluation/summary.json) · [Every case](evaluation/rows.jsonl) · [Source and artifact hashes](evaluation/manifest.json)

The unit suite exercises extraction boundaries, malicious/ambiguous inputs, Boolean/null/integer distinctions, missing-data fields, citation duplicates, valid alternative schedules, all eight pilot billing rules, older access/heldout rules and bounded arithmetic. Independent review and its commands are retained under `review/`.

Only saved committed final text is evaluated. This pass cross-checks two archived representations of each final; it does not repeat the complete native recording replay. Historical source-support metrics remain separate and unknown where no linked review provides them. Explanation truthfulness is not judged by this deterministic grader. Debugging success means passing the preserved finite public/held-out domains, not mathematical equivalence for all inputs.

This is an additive evaluator with no live-collector integration and no prompt edits. A future protocol can adopt it after a prospective versioned decision. The original qualification outcomes remain historically binding. Changes and results are local and unpushed.
