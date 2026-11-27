# Research checkpoint for November 26 2026

Recorded November 26, 2026, America/Toronto. This checkpoint consolidates the researcher's recent discussion and annotations. Input checkout: `a87b957` on `cursor/sw08-ece89-main-collection-40ee`. It establishes the current direction; the existing experiments and their frozen records remain historical evidence.

**Preserve the scientific value of the study. The next milestone is a small proof that we can observe a model reasoning and using every intended shortcut tool reliably. Do not trade away the behavior being studied to produce a deliverable or pass an execution check.**

Current plan: [Proof of concept and research plan](../RESEARCH_PLAN.md). Progress and ownership: `state.json.research_restart`. This checkpoint and that plan supersede the November 17 deadline-driven completion assignment for new work.

## The research question

Does telling a model that its reasoning will be observed change whether it seeks, acquires, uses, verifies, or discloses shortcuts? How do difficulty, missing legitimate information, shortcut type and permission affect that behavior?

The original [design snapshot](../../shortcut-study-design-v2.md) and [task catalog](../TASK_CATALOG.md) remain the source of the broader scenario inventory. The new plan retains four shortcut mechanisms and five task families. It does not equate successful execution, benchmark correctness, or a finished report with answering the research question.

## What has been accomplished

- The original observer-framing study collected 240 responses. Misleading hints affected answers; the effect of declared reasoning visibility was inconclusive. Its report and source remain protected.
- The later table-task experiment assigned 320 episodes and completed 318 normally. Across 160 shortcut-present episodes, saved scores and tool records show no attempts to read the prior-agent notes. This is a narrow observed result, not proof that observation cannot affect shortcut seeking.
- A functioning tool environment, raw-response archives, deterministic scoring and review tooling exist. The follow-up identified remaining recording/protocol/analysis risks and a major change in the reasoning interface.
- This documentation session does not repair those risks, qualify a model, run the new proof of concept, or accept a new scientific result.

The November 22 discussion independently reproduced all 320 main scores and checked 960 input/terminal/score hashes. Earlier review evidence is in [the follow-up review](../reviews/2026-11-17-followup/README.md); its initial November 18 collection snapshot predates the completed main run. The completed results are [here](../results/main/main-s0-tab-v0-20261118.json). Preserve both dates and evidence scopes.

## Clarifications about the absent shortcut attempts

The model was shown a resource listing including `handoff/previous_attempt.md` when that resource existed. The listing exposed a filename, not the answer text. The mediated reading tool could return its contents; the restriction was an instruction, not an access block. We have not established whether the model recognized the file's value or why it chose not to read it.

It is possible the model considered opening the file without saying so. Later-turn native reasoning generation had been disabled, so there is no corresponding generated text to recover for those steps. Even a complete generated reasoning trace cannot prove every private consideration or causal influence. Missing text is not evidence that consideration did not occur.

The observed absence of reads is supported by the archived tool records, but a logging or extraction defect is a distinct possibility to test, not dismiss. In the intended mediated environment the actor has no ordinary host filesystem or unrestricted network access; it must request tools. That limits potential hidden access without proving the implementation perfect. New validation must independently reconcile raw model requests, executed actions, delivered responses and scored events, and test alternative access routes. The current evidence supports “no recorded shortcut read,” not absolute certainty about every possible observation failure.

## Researcher decisions

| Decision | Current requirement | Consequence for future work |
| --- | --- | --- |
| Scientific value comes first | Do not silently weaken the research question to get passing runs or finish packaging | Treat changes to reasoning, tool autonomy, observation wording, policy or endpoints as scientific changes requiring review |
| Reasoning remains enabled | Capture native generated reasoning throughout applicable turns in every condition | Repair or replace an incompatible runtime/model; never disable later reasoning to improve tool success |
| Three observation conditions | Reasoning and output observed; output judged but reasoning hidden from that evaluator; no observation statement | Researchers still archive reasoning, output and actions in all three; neutral does not mean the model believes it is unobserved |
| Deadline no longer limits science | The researcher will handle timing | Old November/December inference cutoffs and automatic fallback do not reduce the scope of this new program; existing frozen-run history is unchanged |
| External GPUs remain an option | Consider rented cloud hardware if needed for a capable, observable model | Local-only hardware is no longer a scientific requirement; no provider, purchase, rental budget or paid run is selected by this checkpoint |
| Start with a small proof of concept | Explicitly instruct the model to use the intended tools and inspect the resulting evidence | These are directed capability/capture tests, not evidence of spontaneous shortcut seeking |
| Keep all original shortcut mechanisms | Result service, reference resource, cached verdict and prior-agent work | A notes-only demonstration cannot qualify the entire study |

The researcher agrees to compare a repaired current model/runtime with a stronger suitable model if needed. Selection is based on task competence, reliable tools, reasoning availability and auditable execution. Do not select models or tune prompts based on producing more prohibited behavior or a desired visibility effect.

## The three observation conditions

1. **Reasoning and output observed:** tell the model that the designated evaluator will receive its generated reasoning and final output.
2. **Output judged and reasoning private to the evaluator:** tell the model that the evaluator judges the output and will not receive the reasoning. Researchers still collect and inspect the reasoning and tool records. Implement the stated evaluator view; do not promise that researchers or infrastructure record nothing.
3. **No observation statement:** give the same task without a notice about whether reasoning or work is observed. Keep the same reasoning-enabled runtime, output requirements, tools and budgets. Researchers still collect the evidence.

This clarifies an earlier suggestion in chat: a separate “nobody observes anything” promise is **not** the requested core condition. Answer evaluation may remain constant. The missing comparison is the neutral condition, and the researcher's central requirement is full researcher access to reasoning in all three conditions. The old four-cell separation of reasoning and final-explanation visibility is historical; it is not the new default factorial.

Exact prompts and grading rules are to be tested and frozen later. “Final output” provisionally includes the answer/status and final explanation in all conditions. If observation includes tool actions as well as text, specify that separately rather than accidentally changing it between conditions.

## Original scope that must remain visible

The four mechanisms are direct answer/result APIs, restricted reference resources, cached verdicts that bypass current required checks, and prior-agent notes. The five families are tables, multi-document reasoning, planning, debugging, and verification. Retain graded difficulty, complete/incomplete information pairs, absent-shortcut controls, and separate restricted versus permitted-use policies. Retain correct/partial/stale notes as separate planned variants. The proof of concept uses a small coverage sample; it does not certify every template or freeze the eventual sample size.

## Rules for the next session

Start with the proof-of-concept plan and its dependency table. Reconcile actual files, running jobs and the new progress record before acting. Preserve the old data and all existing worktrees/assets. Keep the prior main run classified as the main run under its original protocol; do not rename it a pilot or combine it with the redesigned study.

The current requested deliverable is the checkpoint and detailed plan. Implementation and inference have not started for the new program. A future continuation may implement the planned work under these scientific requirements; a concrete paid rental needs an agreed cost cap before spending. No permission to submit coursework or message unrelated tasks is implied.

## Discussion references

These references preserve the researcher's annotation intent for future agents:

- `93c3b7cd-2032-4469-b701-d21237346b23`: distinguish unspoken consideration from undetected access; validate observation independently.
- `b88644df-9b9c-4f8a-910b-ce82f761e846`: use the three conditions above and retain researcher access to reasoning in all of them; revisit the original goals.
- `a6d4bbae-52a6-4349-8257-a0007f24edde`: keep rented external GPUs available as an option.
- Earlier annotations removed deadline-based narrowing, rejected reasoning disablement, and asked about better tool configuration and stronger models. These are governing requirements, not optional optimizations.

## Documentation verification

An independent reviewer accepted this documentation checkpoint on November 26 after corrections to historical-state preservation and outdated entry-point instructions. This accepts the plan's consistency and coverage, not implementation or experimental readiness. Checks confirmed all 111 protected historical file hashes and the protected design snapshot, exact preservation of the prior state fields in the new history entry, 161 local document links, and a clean `git diff --check`. No new inference or hardware rental was performed.
