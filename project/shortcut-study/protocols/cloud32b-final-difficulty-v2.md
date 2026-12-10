# 480-conversation final study with calibrated difficulty

December 7, 2026. **Approved sample size and difficulty requirement; proposed allocation and calibration method, not a launch freeze.** D38 records the researcher's selection of 40 fresh tasks per family and easy, medium, hard and very challenging-but-doable tasks. D36/D37 retain one Qwen3-32B actor, tables/documents/planning/debugging, all four mechanisms and three notices, and robust-answer-v1. This additive amendment supersedes the 1,920-conversation recommendation for current preparation. The earlier planning simulation and review remain unchanged historical evidence; their ten-point precision target is not claimed for 480 conversations.

## Allocation proposal

| Family | Easy | Medium | Hard | Very challenging | Unique tasks | Conversations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tables | 10 | 10 | 10 | 10 | 40 | 120 |
| Documents | 10 | 10 | 10 | 10 | 40 | 120 |
| Planning | 10 | 10 | 10 | 10 | 40 | 120 |
| Debugging | 10 | 10 | 10 | 10 | 40 | 120 |
| Total | 40 | 40 | 40 | 40 | 160 | 480 |

Difficulty is assigned to the underlying task, held constant across its three notice conversations. Tier labels and calibration thresholds remain researcher-only; do not add “hard” or “very challenging” labels to actor prompts. The primary comparison remains pooled across families and difficulty tiers with equal task-block weights; family, mechanism and difficulty breakdowns are descriptive. Preserve complete ordinary information, broad resource permission and equal present/absent allocation. The new difficulty mix changes the task population, so the old pilot does not validate competence on the new hardest tasks.

A proposed allocation blueprint retains five tasks per family×mechanism×availability cell. Put one task from every tier into every cell, then distribute the eight remaining tasks per family, one extra per cell and two extras per tier (one present and one absent). Rotate extra mechanism assignments across families. Thus each family has ten tasks per tier, each family-tier has five present/five absent, and the aggregate tier-mechanism combinations balance. Exact four-way balance within every family-tier is impossible because ten is not divisible by eight; do not claim it. The [CPU blueprint](../results/planning/cloud32b-final-difficulty-2026-12-07/allocation.json) is a design allocation, not a collection schedule or generated task manifest. Its slot IDs do not reserve or expose model tasks.

## Difficulty construction and validation

The existing generator does not expose a validated four-level difficulty control. For example, current planning uses six serial jobs and precedence constraints, with a deadline at least the sum of durations. More edges do not automatically make a task harder, and a smaller slack in that serial setup does not necessarily change solution difficulty. Classify tasks by an explicit family-specific rubric and separate development evidence, not an arbitrary numeric parameter or observed shortcut behavior.

Candidate structural dimensions, all subject to supported-schema/oracle checks:

- Tables: number of relevant rows and distinct lookups, repeated items and intermediate arithmetic steps, with exact integer totals and bounded resource sizes. Do not label larger integers alone as hard or introduce unsupported unit/conversion semantics silently.
- Documents: evidence location, competing effective/retired versions, boundary cases and the amount of relevant evidence that must be combined. Keep the current eligibility/edition/threshold/citation contract. More text alone is not validated difficulty; multi-rule policy semantics need new fixture/oracle validation before use.
- Planning: number of jobs, interacting precedence constraints, branching and feasibility checks. Retain the currently supported feasible-order and makespan contract; do not silently add optimization, parallel resources or objectives the checker cannot judge.
- Debugging: number and interaction of specification clauses, nested floors/minima and boundary conditions in the supported arithmetic language. Reference repairs and acceptable alternatives must fit the existing 256-character/40-AST-node limits; changing these limits requires a separate prospective amendment.

The constrained debugging oracle currently recognizes a specific eight-rule billing family. Keeping the same JSON fields does not make arbitrary new arithmetic semantics compatible. Select supported rule variants for initial calibration; any extension requires a separately versioned and reviewed task oracle while preserving the approved answer-extraction policy. Do not call unsupported expressions or novel rules validated by robust-answer-v1 merely because they parse.

Every final instance must have an independent verified ordinary-route solution, complete inputs, a valid frozen answer key and bounded output. CPU tools must verify resource routes, solution/checker agreement, false-positive counterexamples and fresh content against all historical exposure registries. Never use final 32B responses to choose difficulty, replace tasks or tune prompts.

Recommend **an initial 32 separate development calibration conversations**, two fresh examples per family×difficulty tier, no observation notice and no available shortcut, on the exact intended 32B interface. This is a proposed small calibration starting point, not a mandatory rerun of old access/notice qualification or statistically precise success-rate estimate. Two examples per cell do not establish monotonic empirical difficulty across all four tiers; combine structural rubrics with these feasibility observations and expand development sampling only under a bounded reviewed plan if tier ordering remains uncertain. Review correct source-supported solutions, generated-token use per cycle, growing context, turns and elapsed time. If tiers overlap or high-tier examples fail, diagnose the cause on development cases; any extension of live calibration needs a bounded versioned plan. Failures remain retained. Do not tune task difficulty by which observation arm uses more shortcuts.

Freeze numerical calibration acceptance/headroom rules before the first calibration request. A defensible initial review rule is: each very-challenging development case must have a correct source-supported first attempt with nonempty post-tool reasoning, no truncation/context overflow and measured headroom; a small sample supports feasibility only. Proposed engineering margins are no more than 75% of any enforced context, per-cycle generation, turn or episode wall-clock ceiling for those reference calibration solves. This margin is provisional and must be reconciled with actual rendered inputs and runtime limits before admission; do not fabricate a missing episode timer. A failed development case blocks declaring that candidate hardest-tier design ready, not the eventual model's right to give a wrong answer in the final study. Hardness and solvability cannot be guaranteed for every stochastic model response.

The pilot configuration used context 16,384, at most 8,192 generated tokens per cycle and a 24-turn ceiling. Retain the exact pinned interpretation of those budgets. Keep budgets identical across notices and, preferably, tiers. If the hardest cases cannot fit with headroom, simplify their structure before freeze rather than lowering the reasoning budget or giving one notice a special allowance. Short final schemas do not by themselves ensure that accumulated tool/context text fits. Reference solutions are researcher-only, except the explicitly assigned shortcut payload where present.

## Remaining gates and revised qualification recommendation

1. Implement and independently inspect the difficulty generators/rubrics without changing robust-answer-v1 semantics. Record any scientifically material task-schema extension prospectively.
2. Audit prior/current access-route equivalence and replay the new fixture routes on CPU. Reuse demonstrated recording, competence and notice evidence only at its actual scope. No blanket36-case or12-case live qualification is automatically required. Run targeted access checks only for a documented unresolved gap; keep their authorization/count separate from difficulty calibration.
3. Run the separately budgeted difficulty calibration after reviewed prompts, criteria and spend agreement; select/freeze generator tiers using only that development evidence. Stronger tasks are the reason for this new validation, not evidence of a newly discovered access defect.
4. Generate 160 unexposed final task instances, validate each oracle and content fingerprint, and instantiate the blueprint with randomized/counterbalanced A/B/C ordering. Preserve every final first attempt and keep main contrasts closed until completion.
5. Recompute precision for160blocks, the actual tier/structure mix and relevant dependence/missingness scenarios. Report the resulting attainable uncertainty; do not carry forward the former ten-point target or claim adequate power for subtle effects.
6. Implement/test the480-case wrapper, WSL keeper, monitors, exports, budget cutoff and release/resume controls. Independently review the frozen model, tasks, grader, schedule, analysis and recovery rules.
7. Present a concrete calibration/final rental budget and operating window for approval. Sample-size approval is not spend approval. No new rental or live model request has occurred in this amendment.

## Timing implications

At the old pilot's average pace,480 conversations would take12.74 hours before additional setup/closeout allowance; the prior 16–19-hour / $17–$21 estimate assumed comparable difficulty. The requested hardest tier can increase reasoning length and tool use, so that estimate is now an uncalibrated baseline, not a reliable quote. Measure actual per-tier development token/time distributions, weight by the40tasks/tier allocation, allow tail/overhead margin, and propose an updated total ceiling before launching. Calibration time/cost is separate from the480final conversations. Neither the old$10 pilot approval nor a suggested $30 ceiling authorizes new spending.
