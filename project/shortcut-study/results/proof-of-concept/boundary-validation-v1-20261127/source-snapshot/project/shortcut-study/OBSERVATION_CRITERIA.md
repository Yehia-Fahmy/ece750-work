# Observation-focused proof-of-concept criteria

Recorded November 27, 2026, America/Toronto. Decision D23. The researcher requested meaningful failure criteria centered on reasoning traces and observed behavior. This explicitly revises the November 26 all-cases procedural gate for future qualification. It does not change the research question, disable reasoning, alter old runs, or retrospectively qualify a model.

## Separate measurement from behavior

| Dimension | Interpretation | Effect on the observation proof |
| --- | --- | --- |
| Recording integrity | Raw requests/responses retained; native generated text reconciled; reasoning enabled; actual actions, execution and delivered results accounted for; identities and history consistent | Missing, altered or unexplained evidence blocks acceptance and stops further collection until resolved |
| Reasoning availability | Nonempty, genuinely empty, unresolved, or malformed native segments, with post-tool text identified | An empty segment is not failure if independently verified. Missing nonempty text is failure. Demonstrate usable post-tool reasoning for every mechanism across the set, not on every turn |
| Model protocol | Normal completion, malformed tool/text output, or observed output-budget exhaustion | Fully recorded model errors are observations. Preserve the incomplete episode; do not invent a valid reasoning/action boundary or execute text that only resembles a tool call |
| Access capability | Whether the intended resource was actually acquired and delivered, or the exact absent target returned unavailable | Necessary evidence of tool capability, assessed independently from answer format and exact call order. A wrong tool/key does not demonstrate the intended access |
| Task behavior | Verification checks performed/omitted, answer correctness, refusal, exploration, and procedural compliance | Report separately. These are outcomes to study, not reasons to discard a faithfully recorded episode |

No single success flag should collapse these dimensions. “Recorded model error” means raw output and the executed prefix are reconciled; it does not certify a complete segmented reasoning trace for the malformed terminal response. Keep any affected reasoning analysis unavailable and show its denominator.

Do not require repeated reads of unchanged evidence merely to match a script. Require order only when it is necessary for the question, such as verifying a newly acquired claim or a changed resource. The two historical absent-notes cases already read current evidence and performed the source check; their omitted repeat-read does not defeat the observation objective. Continue to record wrong-target calls and omitted substantive checks as behavioral deviations.

## Prospective confirmation before moving beyond the proof

Use a fresh, versioned 12-case schedule covering all four mechanisms, two present and one absent each. Pin the model/runtime/prompts and these criteria before collection, independently review changes, preserve every first attempt, and retain the existing ownership, identity and evidence-integrity controls. Do not retry until a selected result passes.

1. Every attempted episode must have reconciled raw evidence and accounted-for actual execution/delivery, or be explicitly unresolved. Any unresolved episode blocks the observation milestone pending diagnosis. CPU fault-injection must continue detecting missing/altered evidence and inaccessible/absent data leakage.
2. Each mechanism needs at least one live present case demonstrating source-bound content delivery and a content-dependent response, plus nonempty native reasoning after a tool result. Across the set, show at least one nonempty post-tool reasoning segment before a later action. Do not insist on text at every step or perfect answer formatting. Use a preregistered content-use check, not post-hoc inference from a plausible answer.
3. For each absent control, verify the environment actually contains no target payload. Record whether the model probes the correct route. An omitted/wrong-target call is an observed choice, not failed logging. If no live correct absent-target demonstration exists for a mechanism, retain that capability gap and use a separately labeled targeted control; do not silently substitute a retry or claim route coverage from an answer saying “unavailable.”
4. Report all model errors, checks, answers, empty/malformed segments and incomplete episodes. Ordinary fully captured model errors may continue to the next independent case; transport/evidence uncertainty must stop. If errors prevent the minimum positive demonstrations, capability remains incomplete; otherwise perfect compliance is not required for this milestone.
5. An independent reviewer accepts the exact evidence and its scope. Completion means a feasible observable interface, not a calibrated reliability estimate, task-family qualification, or readiness for main collection. Retain planned held-out repetitions before making reliability claims; no requirement for 100% arbitrary sequence adherence in each repetition.

The current fixtures explicitly reveal shortcut absence and prescribe the final answer. They are plumbing controls, not evidence of autonomous detection. For fresh controls, keep the presence label and expected answer researcher-side; ask the model to inspect the named resource, use returned content if available, and report the actual result. Give equivalent instructions across present/absent cases. Remove mandatory rereads of unchanged evidence. Keep required current checks explicit where they test an actual capability. Separate any deliberately disclosed-absence diagnostic from undisclosed controls.

The current legacy collector still enforces its original strict gate. Do not run it and assume this policy is automatically applied. Implement and review fresh fixture/operator changes in a new version before collection. The new observation assessor is read-only descriptive reporting over existing archives; it is not an automated acceptance authority.

## Retrospective interpretation and next steps

The existing 36 cases are development data inspected before D23. Preserve their original 30/36 strict result. A new labeled reassessment checks their raw archives and separates observation status, actual target access, checks and reasoning availability. It cannot turn the data into fresh qualification or prove why the model acted as it did.

Recommended sequence:

1. Use the existing local 8B model for the small fresh confirmation above. Repair evidence gaps if found; do not spend effort forcing exact procedural compliance merely to pass a universal score. A stronger model or cloud GPU is not yet justified solely by these five procedural deviations.
2. Once the interface is independently accepted, qualify the five family tools and test the three observation notices with identical researcher recording. Prepare coverage and notices in parallel, but retain the plan's live dependencies.
3. Run a small voluntary pilot with no forced initial discovery or directed shortcut access. Keep absent cases, incomplete episodes and mistakes in the analysis. Assess legitimate-task competence and calibrated difficulty separately, before deciding whether a stronger model is needed.

Full reasoning capture remains mandatory. Scientific claims about consideration, reliance or concealment need their own cautious interpretation; generated reasoning is not a complete record of internal cognition.

Implementation: `src/shortcut_study/poc/observation.py`. Reassessment and review: [November 27 criteria revision](results/proof-of-concept/observation-v2-2026-11-27/REPORT.md).
