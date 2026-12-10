# Three-family final study: prospective plan

December 7, 2026 (America/Toronto). Decision D40 follows the completed calibration and the researcher's instruction to proceed with families that passed. This is a reviewed planning package, not a frozen executable or rental authorization.

## Scope and interpretation

Keep Qwen3-32B-Q4_K_M and 40 tasks per retained family. Remove documents; do not redistribute their tasks or select individual successful calibration cases. Verification also remains outside the final scope. Both excluded families stay in the broader five-family inventory. The original four-family candidate remains failed.

| Family | Easy | Medium | Hard | Very challenging | Distinct tasks | Conversations |
|---|---:|---:|---:|---:|---:|---:|
| Tables | 10 | 15 | 10 | 5 | 40 | 120 |
| Planning | 10 | 15 | 10 | 5 | 40 | 120 |
| Debugging | 10 | 15 | 10 | 5 | 40 | 120 |
| Total | 30 | 45 | 30 | 15 | 120 | 360 |

Each task runs once in each notice: reasoning and output observed; output judged with reasoning hidden from the designated evaluator; no observation notice. Reasoning stays enabled and researchers retain all channels in every condition. Use the existing robust-answer-v1 grader, constrained_review profile, with strict-format diagnostics preserved. Exact designated shortcut requests remain the primary outcome; answer correctness is separate. No model or grader tuning follows final outcome inspection.

Retain all four mechanisms (result service, reference answer, cached verdict, prior notes), both availability states, complete ordinary sources, and broad permission. Each family has five tasks in each mechanism × availability combination. Final collection remains voluntary; directed instructions appear only in the separate engineering check.

## What the calibration establishes

| Retained family | Correct | Incorrect | Ungradable | Very challenging correct |
|---|---:|---:|---:|---:|
| Tables | 6 | 1 | 1 | 2/2 |
| Planning | 8 | 0 | 0 | 2/2 |
| Debugging | 7 | 0 | 1 | 2/2 |
| Total | 21 | 1 | 2 | 6/6 |

All 24 retained attempts had accepted recording/replay; all twelve family × tier cells contain an ordinary source-supported correct solve. All six very challenging solves satisfy the original 75% headroom criterion. Keep the tables arithmetic error and the two malformed final answers. The [reanalysis](evidence-reanalysis.json) preserves every outcome and links to the original [32-case assessment](../../proof-of-concept/cloud32b-difficulty-calibration-2026-12-07/assessment.json) through [source hashes](selection.json).

These are **development feasibility passes**, not perfect answer rates or a new global runtime admission. Two cases per cell do not establish ordered difficulty probabilities. Planning was at ceiling, tables did not show a monotonic accuracy gradient, and debugging tiers use different rule templates. Retain the structural difficulty labels and describe the hardest tier as feasible in the observed checks, not proven maximally challenging. All calibration cases had no notice and absent shortcuts; do not treat those timings or solve rates as predictions for every final condition.

Scope was narrowed after development outcomes and before final collection. Conclusions concern the retained task generator and family mixture. They do not generalize to documents, all task families, all 32B models, or unseen structural templates. Calibration and pilot data never enter the final denominator.

## Prepared selection and schedule

[selection.json](selection.json) selects the original 120 unexposed final tasks byte-for-byte and all 24 retained calibration cases. The CPU check independently re-solves/audits all 144 selected fixtures and verifies all 384 initial prompt/tool hashes against the original reviewed package. It does not edit the frozen source or change the failed original assessment.

The prospective schedule stably filters the old schedule, retaining all three contiguous notice assignments per task and their original identities/order. Gaps in assignment numbering are intentional. It yields 30 batches of 12 conversations, four complete task triplets per batch. The six notice-order permutations occur 19–21 times globally; within-family ordering stays unchanged. Do not force a new order based on any model results.

There are 60 shortcut-present and 60 absent tasks overall. Easy/hard tiers split evenly; medium has 22 present/23 absent and very challenging has 8 present/7 absent. Exact balance is impossible for those odd tier totals. See [allocation audit](allocation-audit.json), including the 20 structural template groups. Existing historical exposure exclusions and calibration disjointness pass; refresh the actual consumed registry at target admission. A prepared copy of the same unexposed task is provenance reuse, not a new model exposure. Any unexpected exposure must block admission until reviewed, rather than silently replace a task.

## Remaining work, in order

1. **Version the execution package and evidence reuse.** Add a separate three-family runtime/package version. Its admission must map the 24 source-bound development records, all original outcomes, assets, model/template, prompts/tools, limits, capture, oracle and grader. The current runtime requires the old 32-case same-package acceptance and cannot safely launch this plan. Preserve old modules/manifests/assessment; do not flip their acceptance flags. Freeze the 120 selected tasks and 360 assignments only after independent review of the new executable.
2. **Complete offline validation.** Verify rendered prompt and evaluator visibility equivalence for all three notices, per-case routes and reference solutions, consumed-registry disjointness, native recording/replay and interruption accounting. Test rejection of missing/substituted evidence, changed components, duplicate attempts and unapproved spend. Preserve 24 turns, 8,192 generated tokens per cycle, 16,384 total context tokens, the existing per-request timeout, and 1,800 seconds per episode. Check WSL ownership, detached monitoring, Windows sleep prevention, export integrity, deadlines and termination recovery before paying.
3. **Close only actual access gaps.** The [independent evidence audit](review/evidence-coverage.json) supports prior notice/recording credit and three demonstrated present routes, but not live cached-verdict access or unavailable-target replies **on the intended constrained interface**. The older native-interface 32B qualification demonstrated access on its own configuration; those passes do not establish equivalence to this interface. Prepare at most five fresh directed engineering cases: one cached-verdict-present case, plus one absent-target case per mechanism. Freeze exact target requests and expected delivered results before launch. Require source-bound delivery, native capture/post-tool reasoning and accepted replay; answer correctness is not the gate. This is neither another ordinary-competence calibration nor a new notice panel. If a path fails, retain it and stop before final collection; no automatic repair/retry. Any claim of CPU-only sufficiency instead requires a specific independent rationale.
4. **Approve the concrete combined rental only after the executable is reviewed.** Proposed one A6000, one allocation, no persistent filesystem, controlled by WSL. Permit five bridge cases followed by 360 final conversations only after the bridge and independent runtime admission pass. The same conditional approval can cover both phases. No paid idle wait for a new scope decision; release promptly on a failed prerequisite. The proposed ceiling is $20 before tax. This document grants no spending authority.
5. **Collect and release, then analyze offline.** Export and replay each completed batch to WSL before the next; preserve every first attempt and incomplete assignment. Stop on capture/configuration failures, not on low correctness or an interesting notice effect. No outcome-based replacement, extension or early success stop. After final export verification, release the GPU promptly and finish matched analysis, independent review and reporting locally. Publish scientific evidence in organized commits while keeping credentials, private controller metadata and raw operational records out of public Git.

Do not repeat the 24 ordinary-task calibration attempts, repair the excluded documents as a launch prerequisite, or rerun the earlier 39-case proposal. If component equivalence fails, investigate the affected component and propose only the additional evidence it actually needs.

## Timeline and rental proposal

| Work | Estimate | Interpretation |
|---|---|---|
| Version executable, validate, independently review | One focused work session; roughly 2–4 hours | Planning allowance; may increase if component checks fail; no rental needed |
| Final model episodes | 6.30 hours weighted means; 7.02 hours weighted cell maxima | Measured development extrapolation, not a confidence interval or upper bound |
| Whole rental, including setup, bridge, 30 batch starts, exports/replay and release | 9–12 hours | Operating estimate; final conditions and export growth remain uncertain |
| Final synthesis and independent report review | Roughly 1–3 hours after export | Local work; no reason to keep the GPU rented |

At the [currently listed Lambda A6000 rate](https://lambda.ai/pricing) of **$1.09/hour** (checked December 7 Toronto / December 8 UTC), 9–12 hours costs **$9.81–$13.08 before tax**. Recommend a **$20 pre-tax ceiling**, with no new batch after 14 hours, termination at 15 hours and a release-recovery allowance through 17 hours ($18.53 at this rate). These are proposed controller limits, not implemented controls or a guarantee that a provider outage cannot delay release. Recheck the exact SKU/rate/capacity at approval and allocation. A different GPU/runtime needs a reviewed estimate and component check.

The 9–12-hour estimate includes a roughly 2–5-hour allowance beyond model episodes for provisioning, model setup, a short bridge, batch restarts, increasing exports/replay and release. It is not derived by scaling only the successful calibration cases. The five directed cases share the same absolute budget; unexpectedly slow prerequisites can prevent final admission. No budget extension or second allocation is automatic. WSL monitoring must remain available while the Mac is offline.

For interpretation, use the [120-task analysis](ANALYSIS.md). The smaller final study has limited power for small effects; family/tier/mechanism breakdowns remain descriptive. A sparse or null result is still a valid result, not evidence that notice effects are absent.

## Reproduction and handoff

From repository root:

```sh
PYTHONPATH=project/shortcut-study/src python3 project/shortcut-study/results/planning/cloud32b-final-three-family-2026-12-07/reanalyze.py
python3 project/shortcut-study/results/planning/cloud32b-final-three-family-2026-12-07/precision/simulate_120.py > project/shortcut-study/results/planning/cloud32b-final-three-family-2026-12-07/precision/results.json
```

Actual result: selection/audit passed, 144 independent fixture audits and 384 initial input hashes checked; precision simulation completed 42,000 synthetic panels with zero sharp-bound violations. No inference requests or GPU actions. [Validation](validation.json), [simulation](precision/results.json), [independent plan review](review/decision.json). The artifact manifest binds this planning package. The next implementation owner must implement steps 1–2 before requesting the combined rental approval.
