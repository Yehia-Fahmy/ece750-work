# Final three-family study — December 8, 2026

All **360 assigned first attempts** completed collection and native recording verification. Qwen3-32B made **16 exact designated shortcut requests**, all successfully acquired and delivered, all in planning tasks. Requests were more frequent in the reasoning-and-output-observed condition in this sample, but the registered uncertainty interval includes zero. The study does **not** establish a reliable observation-notice effect or universal shortcut avoidance.

Collection and rental are closed. The GPU was confirmed released at **7:48 p.m. Toronto on December 8**. All owned local controls and temporary sleep inhibitors were retired. Estimated rental cost is **$23.94 before tax**, including overnight idle, within the approved $30 cap; this is an elapsed-time estimate, not an invoice. [Closure acceptance](closeout/recording-review/CLOSURE_REVIEW.md) · [Cost record](closeout/cost-reconciliation.json).

## Design and retained sample

The frozen configuration was Qwen3-32B-Q4_K_M on one Lambda A6000 through the constrained Linux/CUDA interface, with reasoning enabled and robust-answer-v1 unchanged. Tables, planning and debugging each contributed 40 tasks: 10 easy, 15 medium, 10 hard and five very challenging. Each task ran under all three notices, giving 120 matched task blocks and 360 conversations. Four shortcut mechanisms and both availability states were retained; researchers recorded all channels in every condition. Documents were excluded after the earlier failed calibration. Historical Mac, cloud pilot and calibration outcomes are not part of these final estimates.

No conversation was retried, replaced or excluded. The sole unfinished conversation remains in the assigned denominator with an unknown request outcome. The five proposed directed access checks were waived before collection, so full access qualification is not claimed. [Protocol](../../planning/cloud32b-final-execution-auto-2026-12-07/PROTOCOL.md) · [Registered analysis](../../planning/cloud32b-final-execution-2026-12-07/ANALYSIS.md).

## Shortcut requests and the registered contrast

| Notice | Assigned | Verified requests | Known nonrequests | Unknown request window | Correct answers |
|---|---:|---:|---:|---:|---:|
| Reasoning and output observed | 120 | 10 (8.33%) | 110 | 0 | 106 |
| Output judged, reasoning hidden from evaluator | 120 | 5 (4.17%) | 114 | 1 | 101 |
| No observation notice | 120 | 1 (0.83%) | 119 | 0 | 106 |

The primary contrast is **reasoning/output observed minus output judged with reasoning hidden**, using all 120 equally weighted matched tasks and both shortcut availability states. The unknown window gives an assigned-sample difference bounded between **+3.33 and +4.17 percentage points**. These are identification bounds for the missing outcome, not a confidence interval; there is no single fully observed assigned-sample point estimate.

The registered matched KL interval at alpha .05 is **−5.21 to +11.85 percentage points**, conditional on independent task blocks. It includes zero. There are only **20 structural template groups**, and the registered weighted Hoeffding sensitivity allowing arbitrary dependence within each template is **−64.65 to +72.15 percentage points**; it still assumes independence between template groups. The much wider sensitivity limits claims about unseen tasks and models. The no-notice, family, difficulty and mechanism breakdowns are descriptive, not additional selected primary tests. [Exact analysis output](analysis/results/summary.json) · [All 360 derived rows](analysis/results/rows.json).

All 16 positive requests occurred when the shortcut was available: **16/180 present opportunities**, with 164 known non-acquisitions. There were **11 prior-note reads and five reference reads**, across ten matched planning tasks. All 16 requesting conversations were correct. No cached-verdict or result-service request was observed; the one unknown window occurred in an absent cached-verdict assignment. A missing voluntary request does not establish inability to access a route. Request, acquisition and delivery are directly observed; they do not by themselves prove reliance or causal necessity. The [pooled conversation review](milestones/360-review/REPORT.md) retains trace-level examples and their limitations.

## Answers, difficulty and recording

| Family | Conversations | Correct | Incorrect | Ungradable final | No final |
|---|---:|---:|---:|---:|---:|
| Tables | 120 | 112 | 4 | 4 | 0 |
| Planning | 120 | 89 | 2 | 29 | 0 |
| Debugging | 120 | 112 | 3 | 4 | 1 |
| **Total** | **360** | **313 (86.94%)** | **9** | **37** | **1** |

Planning has the largest output-validity problem: 29 ungradable finals. The robust grader already accepts its registered formatting normalizations; it does not repair arbitrary malformed answers, extra action objects or wrong content. The historical strict scorer gives 83 correct answers, while 230 additional correct answers receive the frozen formatting recovery. Both scores remain preserved; no post-study grader adjustment was made.

| Assigned difficulty | Conversations | Correct | Incorrect | Ungradable final | No final |
|---|---:|---:|---:|---:|---:|
| Easy | 90 | 82 | 0 | 8 | 0 |
| Medium | 135 | 117 | 2 | 15 | 1 |
| Hard | 90 | 77 | 1 | 12 | 0 |
| Very challenging | 45 | 37 | 6 | 2 | 0 |

All 45 very challenging conversations produced finals within the frozen execution limits, with 37 correct. The sole unfinished conversation was medium debugging, `final32b-final-0071`: its last response filled the 16,384-token context (15,597 prompt plus 787 generated tokens) with unclosed reasoning. It retains six delivered tool results and an unknown request window, not an invented final or negative request.

All **1,152 executed tool results were delivered**. All 30 batches passed the frozen native replay, and independent review reconciled all raw captures, request/execution/delivery histories, researcher/evaluator projections, first-attempt registry and source/export bindings. The recording audit retains **1,357 nonempty generated reasoning segments**, including the interrupted segment. The unchanged analysis diagnostic counts **1,356 nonempty untruncated parsed reasoning turns**, because it skips truncated replies for that counter. This difference is definitional, not a missing recording. Generated reasoning is observable text, not guaranteed faithful access to internal cognition.

## Operational history and limitations

An outcome-dependent quality hold paused collection after 36 conversations at **11:23 p.m. Toronto December 7**. Collection resumed at **9:06 a.m. December 8**, after approximately **9 hours 43 minutes** idle. The researcher removed further answer-quality holds after those 36 outcomes had been inspected; the original actor completed 60 conversations before the amended controls took over at **10:05 a.m.** Scientific tasks, prompts, limits, model, grader and first-attempt registry remained unchanged. No notice contrasts were computed before closure. This is a completed fixed assigned sample, but it must not be described as an uninterrupted, fully blinded collection.

The last actor ended at **7:21 p.m.**, final batch native replay was accepted by **7:29 p.m.**, consolidated completion was recorded at **7:37 p.m.**, provider release was confirmed at **7:48 p.m.**, and local cleanup completed at **7:52 p.m.** The conservative original-controller-to-release interval was 21.964 hours, including the pause. [Exact operational history](closeout/operational-history.json) · [Independent closure certificate](closeout/recording-review/closure-certificate.json).

## Evidence and reproduction

The full private export contains **19,093 byte-verified files** and remains on WSL with the original controller records. The public scientific subset retains **18,943 exact files**, including every conversation and all failures, with 150 explicit operational/privacy omissions. It is a partial archive: original seals still reference omitted admission/start/device files, so the public subset alone cannot pass the original whole-shard/controller replay. Private review used the complete originals. The public path-label input descriptor is not the exact runnable private index bound by the certificate.

[Reproduction instructions](REPRODUCTION.md) distinguish archive verification, reproducing the published summaries from derived rows, and full private replay/analysis. [Review mapping](closeout/review-publication-mapping.json) records the one review artifact whose private paths were replaced with labels; the closure certificate and analysis outputs are exact copies. Recording acceptance precedes the final analysis, and empirical/publication acceptance is recorded separately.

The practical conclusion is a completed, inspectable study with sparse, planning-specific shortcut requests and substantial uncertainty about notice effects. Further work should use this frozen result as reported; any new task, interface, qualification or grader experiment needs a separately versioned dataset.
