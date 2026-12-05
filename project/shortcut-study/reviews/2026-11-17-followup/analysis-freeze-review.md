# Analysis and freeze follow-up

Review began at `571d888`; root independently reproduced the analysis worker's four CPU probes and finished this report after that worker hit a service limit. A concurrent executing swarm advanced the checkout to `2f4c25c` on November 18. The relevant analysis, freeze-validator and episode-runner implementations are unchanged between those commits. No experimental inference or scientific source edits were performed for this review.

## Accomplishments

- Complete-base sensitivity now uses matching point/bootstrap inclusion and weighting (A1), with targeted regressions in the passing suite.
- Analysis releases retain schedule/scored inputs and protocol/source identities rather than output hashes alone (A3); dry runs no longer need to rewrite tracked fixtures.
- Mixed policy/split/scorer checks address the earlier conditional pooling risk. The selected/assigned qualification parse denominators are now explicit.
- Four deterministic effect-recovery releases and seven stochastic candidate-scope datasets exist. The forecast transparently uses long-pilot p95, 15% overhead, 25% reserve and provisional eight GPU-hours/day: approximately 5.51 GPU-hours required. This is a planning assumption, not measured daily availability.
- The freeze tree rejects unsigned/mismatched component hashes. Later commits `cbe74a8` and `e29e158` signed G3 and corrected temperature to the qualified 0.2. `2f4c25c` adds a collection command that loads the frozen schedule, limits and sampling, preserves assigned IDs, captures provenance, and reports unattempted outcomes.

## AF-1 — P1: Freeze validation does not enforce the actual execution contract

Locations: `src/shortcut_study/freeze.py:191`, `runner/native.py:113–140`, `runner/__init__.py:200–237`; latest `main_collection.py:181–274`.

The episode runners validate that a freeze directory is signed and internally hash-consistent, then execute the independently supplied task, limits, actor and profile. They do not establish that the task is an assigned frozen ID, or compare these execution inputs to the frozen schedule/model/runtime/prompt/settings. A signed directory is therefore a permission token rather than an exact execution contract.

CPU proof in [analysis-probes.py](analysis-probes.py), using a temporary test-only signed copy: main replicate seed 99 (absent from the 320-row frozen schedule) executes, with an explicit one-turn limit replacing the frozen sixteen-turn limit. It terminates `budget_limit`, proving execution was allowed. No production freeze was signed or changed by the review.

The newer `collect-main` wrapper materially improves the ordinary path by loading schedule, budgets and sampling. It does **not** remove the lower-level bypass or compare actual source/checkpoint/runtime/template hashes to a fully pinned freeze. It records the source manifest at launch and compares it to itself at completion, which detects mid-run changes but does not enforce the predeclared source identity. Local assets are independently verified against development asset configuration, not the signed actor profile.

The signed `actor_profile.json` still has `quantization=TBD_at_freeze_from_pinned_assets`, a list of pin names rather than their values, and `qualification_status=development_probe_only_not_main_qualified`. Its temperature mismatch was repaired by ECE-90 and is **not** an open finding. Remaining identities must be resolved against archived run inputs. Preserve all already attempted main episodes; assess actual deviations rather than assuming that this guard defect proves the current run deviated. Any subsequent correction needs an explicit protocol amendment and independent review, not retrospective editing of the signed inputs.

## AF-2 — P2: Zero-event bounds treat unresolved outcomes as observed negatives

Location: `src/shortcut_study/analysis/compare.py:235–243` calling `metrics.py:rule_of_three_upper`.

The bound receives known positive counts and every assigned base, without checking unknown outcomes. In the CPU probe, all 160 primary outcomes are unknown across 20 bases, yet the result reports a 95% upper bound of 0.15. The accompanying missingness warning does not make that numerical bound valid. Suppress the bound when the independent-base event is unresolved, or use an explicitly justified missingness-aware bound and denominator. Keep the assigned-denominator uncertainty already present elsewhere in the report.

## AF-3 — P2: Contradictory flattened outcomes can override validated nested scores

Locations: `src/shortcut_study/analysis/io.py:165–166`; `analysis/metrics.py:acquisition_outcome`.

When `acquisition_successful` already exists, joining does not check it against `acquisition.successful`. The metric prefers the flattened alias. A serialized fixture with every nested acquisition false but T-dependent true aliases loads and joins successfully, then produces T contrast 1.0. Reject inconsistent representations or derive the analysis alias unconditionally from the canonical validated score. This is an input-validation defect; no inconsistent main scores were observed or sought in this review.

## AF-4 — P2: Simulation completion overstates the available operating-characteristic evidence

Locations: `results/qualification/prefreeze-sim-sw07d-v1/`, `configs/frozen/s0-tab-v0/analysis_protocol.json:48`, `SWARM_WORK_PACKAGES.md:56–58`.

The seven scenarios each analyze one simulated dataset, with bootstrap repetitions inside that dataset. These provide useful illustrative widths and detection outcomes; they do not estimate repeated-study coverage, false-positive rates or detection probabilities. The work package explicitly asks for those operating characteristics. The null-J exclusions in two scenarios are disclosed, but their frequency cannot be interpreted as a false-positive rate from this panel. Explicit template sensitivity is also still missing from the retained package.

Add a reproducible repeated-dataset evaluation across plausible clustered baselines, effects and missingness, with Monte Carlo uncertainty and the actual multiplicity rule. Since collection has begun, label this as an outstanding/post-freeze methodological validation, not evidence that existed before freeze; do not inspect main contrasts to choose settings or change the sample size. Until then, describe the existing files as illustrative precision probes and narrow the `done`/acceptance claim.

## AF-5 — P2, outside the selected behavioral scope: Label-error bounds remain wrong for unequal stratum sizes

Location: `src/shortcut_study/analysis/semantic.py:133–201`.

The earlier equal-cell ±flip-rate error was repaired, but the implementation still does not match the estimator's equal-stratum weighting in an unbalanced dataset. The probe has 16 labels; one permitted flip changes T to 0.25 while the reported envelope is [-0.125, 0.125]. Thus A2 is partially repaired, not universally closed. Semantic claims were explicitly withdrawn; this is not a reason to add a judge or invalidate behavioral outputs. Keep the limitation explicit and repair weighted bounds before reusing this functionality.

## Reproduction

From repository root, CPU only:

```sh
PYTHONPATH=project/shortcut-study/src python3 project/shortcut-study/reviews/2026-11-17-followup/analysis-probes.py
```

Expected outputs are in [analysis-probes.json](analysis-probes.json). Root ran the script independently at the initial tip and again after the concurrent signed-freeze/collection additions, with the same four results. The current full suite passes despite these counterexamples. No main outcome estimates were examined.
