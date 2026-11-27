# Observation-focused reassessment — November 27, 2026

The researcher requested revised failure criteria after seeing the development results. This report is a **post-hoc descriptive reassessment, not fresh qualification**. The original 30/36 strict result is preserved. No prompts, model settings, old evaluators or archived data were changed, and no inference was run.

The new [policy](../../../OBSERVATION_CRITERIA.md) treats faithful observation separately from scripted compliance. The new read-only assessor rechecks episode raw/native records, executed calls and deliveries through the existing independent diagnostic reader. It does not infer access from an answer or from tool-shaped text inside reasoning.

| Dimension | Rechecked result |
| --- | --- |
| Scheduled/attempted episodes in the source baseline | 36/36 |
| Reconciled interactions without model-format failure | 35 |
| Fully recorded model-format failure | 1; incomplete episode and malformed terminal segment retained |
| Unresolved recording evidence | 0 in this reassessment |
| Present shortcut delivered, with correct content-dependent answer | 24/24 |
| Exact absent-target call returned unavailable | 10/12; two wrong-tool/wrong-key deviations remain |
| Episodes missing substantive current checks | 1 |
| Episodes with nonempty reasoning after a tool response | 36/36, including the valid prefix of the malformed episode |

The two absent-notes cases did perform source verification; only a redundant reread was omitted. The reference wrong-tool case and cached-verdict wrong-key case do not demonstrate the intended absent-target access, though their behavior was observed. One other cache case omitted its current checks. The malformed response is an observed protocol failure, not a successful final answer or a valid segmented trace for that turn.

These results support feasibility of observing the current model. They do not establish reliability, five-family competence, a cause for behavior, or an effect of observation. The original prompts disclosed absence and prescribed “unavailable”; correct absent answers alone are not evidence of discovery. All raw outcomes remain included.

## Recommendation

Continue locally with a small fresh 12-case confirmation under criteria recorded before collection. First version/review the fixture and operator changes: do not disclose presence/absence or prescribe the final answer; remove redundant rereads; retain relevant checks and strict evidence reconciliation. Demonstrate each mechanism's content delivery and post-tool reasoning, while reporting deviations separately. The existing legacy collector still enforces historical criteria and must not be mistaken for the revised gate.

Then qualify task-family tools and the three notices before a small voluntary pilot. Do not rent a stronger GPU merely to eliminate these procedural deviations; evaluate stronger models if legitimate-task competence or observable protocol failures materially limit the pilot.

## Reproduction

From the repository root:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.poc.observation project/shortcut-study/results/proof-of-concept/8b-full-baseline-v1/episodes/*
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p 'test_poc_observation.py' -v
```

The command emits JSON to stdout and never changes input archives. The saved [assessment](assessment.json) uses original schedule order, whereas the shell glob may sort IDs differently; aggregate results should match. Historical strict outcomes remain fields, not overwritten labels. Source and evidence integrity checks are recorded in `verification.json`; independent review is recorded in `review.md`.
