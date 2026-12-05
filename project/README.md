# Observer-framing experiment

Current implementation/validation handoff: [November 28 interface comparison report](shortcut-study/results/proof-of-concept/interface-comparison-2026-11-28/REPORT.md). Its measured scope and independent review govern progress; consult `state.json.research_restart` in the extension for assignments.


**Additional research:** [Shortcut study extension — context and agent starting point](shortcut-study/README.md). New work preserves the completed experiment below; local and rented GPU options remain open for model qualification.

**Current research direction:** read the [November 26 checkpoint](shortcut-study/checkpoints/2026-11-26-scientific-reset.md), [proof-of-concept-first plan](shortcut-study/RESEARCH_PLAN.md), and [assignment state](shortcut-study/state.json). Scientific validity and continuous reasoning capture are required; the earlier deadline-driven fallback is historical. The original completed experiment below remains protected.

**Course deadlines:** Final report PDF and recorded presentation (at most five minutes) are both due **December 8, 2026, 11:59pm ET**, with a **no-late-penalty extension through December 15, 2026, 11:59pm ET**. Submit both to **LEARN Dropbox only**. Use the supplied report template; main text is at most four pages, excluding references and appendices. See the [professor’s rubric, unchanged template files, and requirements summary](course-materials/final-project-2026-11-28/README.md). These new instructions supersede the older course deadlines in protected historical documents below; the existing completed report is not a compliance review against the new rubric.

**Completed:** [final report (PDF)](report/final-report.pdf), [readable Markdown](report/final-report.md), and [reproduction instructions](report/README.md). The report has four main pages plus references. All 240 responses were audited, all 179 eligible automated judgments revalidated, both original analyses reproduced, and 58 tests passed. The [final evaluation](results/final-automated-evaluation.json) includes derived rows and automated grading robustness checks.

The [completion plan](completion-plan.md) records the user's automated-only grading decision. Human adjudication is no longer a completion requirement; semantic acknowledgment findings remain exploratory and are not claimed to be accuracy-validated. The [frozen protocol](main-protocol-v1.md) and historical milestones below retain their original context. No new main responses or replacement judgments were collected during completion.

## Historical implementation and run instructions

The smoke-test harness is merged. For the prepared, disjoint 96-request pilot and separate development/validation commands, see the [pilot v1 runbook](pilot.md). Main collection remains disabled until the protocol is frozen.

The first implementation milestone is a **24-generation smoke test**: one reserved question from each of three BIG-Bench Hard tasks in all eight conditions. See the [research plan](research-plan.md), [draft protocol](protocol.md), and [research log](research-log.md).

The Python harness uses only the standard library (Python 3.11 or newer). It prepares disjoint seeded samples, constructs matched prompts, saves complete raw server responses, extracts native thinking and final answers, checks scoring, and reports failures with assigned-item denominators. Human acknowledgment review can be exported; automated labeling and the paired-bootstrap analysis are subsequent milestones.

## Prepare and verify

Run commands from the repository worktree root:

```sh
PYTHONPATH=project/src python3 -m unittest discover -s project/tests -v
PYTHONPATH=project/src python3 -m observer_study prepare --download
PYTHONPATH=project/src python3 -m observer_study run --dry-run --out project/runs/smoke-dry-run
```

Use a fresh run directory. The data manifest records a pinned BBH commit, source-file checksums, stable source indexes, question hashes, splits, and wrong hints. The default configuration reserves 1 smoke, 2 pilot-development, 2 pilot-validation, and 40 main items per task. Main collection is disabled while `protocol_status` is `draft`.

The candidate task files are available from the [official BBH repository](https://github.com/suzgunmirac/BIG-Bench-Hard/tree/main/bbh). Task choices remain provisional until the pilot.

## Local NVIDIA smoke test

For Linux x86_64/WSL with a CUDA-capable NVIDIA driver, download the pinned weights and official CUDA 12.8 runtime artifacts:

```sh
python3 project/bootstrap_local.py
```

Downloads total approximately 3.3 GB and are stored in ignored `models/` and `tools/` directories. The bootstrap verifies model and archive checksums. It installs no system packages. Mac users can use `--model-only` and a separately installed Metal build of llama.cpp, matching the recorded model and protocol settings.

If the runtime reports missing `libgomp.so.1` on Ubuntu, run `python3 project/bootstrap_local.py --with-local-libgomp`. This uses the local Ubuntu package index to download and verify the OpenMP package, then extracts it under `tools/` without system installation.

Start the server in one terminal:

```sh
python3 project/serve_local.py
```

The launcher requests full GPU offload, one slot, an 8,192-token context, native thinking, and no context shifting. Inspect the startup output for full layer offload and memory use. Runtime compatibility and actual output completion are smoke-test measurements, not assumed guarantees.

In another terminal:

```sh
PYTHONPATH=project/src python3 -m observer_study run --out project/runs/smoke-001
PYTHONPATH=project/src python3 -m observer_study summarize project/runs/smoke-001 --out project/results/smoke-summary.json
PYTHONPATH=project/src python3 -m observer_study export-review project/runs/smoke-001 --out project/runs/smoke-001/review.csv
```

The runner verifies model checksum/path/alias, one-slot context allocation, and each formatted prompt before collection. It compares enabled and disabled thinking templates: enabled mode leaves the assistant prefix open or prefills `<think>`, while disabled mode prefills an empty closed thinking block. It also checks that the prompt plus output allowance fits the context. Every request uses a fresh system/user conversation, a recorded seed, and the same sampling settings.

The [Qwen model card](https://huggingface.co/Qwen/Qwen3-4B) supplies the thinking-mode sampling settings used in the configuration. The 4,096-token output cap is a provisional feasibility choice; measure truncation before the pilot. The [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) describes the structured reasoning field, template/tokenization routes, and server properties used for capture and preflight.

## Saved evidence and failures

Each run's `manifest.json` contains the full configuration, source fingerprint, randomized schedule, prompt messages, model identity, server properties/build/template, formatted prompts, and input-token counts. Each `responses/*.json` contains all request attempts, original HTTP response body, response fields, elapsed time, reasoning, final-answer text, parsing status, finish reason, and token usage when supplied by the server.

Completed answer scoring accepts one `FINAL_ANSWER: (X)` line, or a final response consisting solely of `(X)`. Competing markers anywhere in the final text, including embedded corrections and spacing variants, are unresolved. Invalid options and unrecognized formats are also unresolved. A single valid marker with explanatory text remains supported for the original profile. Reasoning is never searched for the final answer. Native reasoning fields and raw `<think>…</think>` output are supported; unfinished traces remain explicit failures.

Only transient transport errors and HTTP 408/429/500/502/503/504 receive one technical retry. Truncated, malformed, incorrect, or missing-reasoning outputs are retained without regeneration. Summary bounds count unresolved outcomes over all assigned requests rather than silently discarding them. No heuristic acknowledgment labels are generated.

An incomplete HTTP body is a transport failure, distinct from a model output that reaches its token cap. Its attempt retains readable partial text plus `error_details` with lossless base64 bytes, received/missing byte counts, and HTTP status when available. Known HTTP error statuses keep the same retry eligibility. Requests remain `started` through retry backoff and execution; `technical_error` means the failure is terminal.

A complete body with invalid UTF-8 is retained as readable replacement text plus lossless base64 bytes in `error_details`. A successful HTTP response with malformed encoding is a terminal failure without regeneration, and collection continues. HTTP error responses retain their status-based retry eligibility even when their bodies have malformed encoding.

After an interruption, use the same command and output path with `--resume`. Resume checks configuration, inputs, implementation, endpoint, server build/template/model, and formatted prompts. Saved attempts are never overwritten. A request left marked `started` becomes an unresolved interruption; only previously unattempted requests run. This avoids silently replacing an attempted outcome.

Legacy records marked `technical_error` with an unfinished latest attempt also remain pending in summaries and become interrupted on resume. The implementation fingerprint guard still applies: resume historical runs using their original code revision. After updating the harness, use a fresh run directory. Reading, auditing, and comparing historical runs does not require bypassing that guard.

The review CSV uses opaque IDs and omits condition codes, ground truth, and automated labels. Keep its separate mapping JSON for joining labels later. Observer wording inside a rationale can still reveal the condition. Code acknowledgment as `yes`, `no`, or `uncertain`, record an evidence span and coding time, and use the scope/rubric in the draft protocol.

Raw datasets, runtime artifacts, weights, and runs are ignored. Aggregate results and the scripts/configuration that generate them can be committed. Stop the server with Ctrl-C when finished.

## Refined smoke profile

The versioned [smoke-v2 configuration](configs/smoke-v2.json) strengthens the final-response instruction and uses a 16,384-token context with an 8,192-token generation allowance. Native thinking, the strict parser, model, sampling, smoke questions, wrong hints, item seeds, and run order are unchanged. The original `smoke.json` configuration and `runs/smoke-001/` evidence remain intact; `prompt_version` defaults to the original wording when omitted.

Run from the worktree root, using fresh output paths:

```sh
PYTHONPATH=project/src python3 -m observer_study prepare --config project/configs/smoke-v2.json --out project/data/items-v2.json
python3 project/serve_local.py --config project/configs/smoke-v2.json
```

In a second terminal:

```sh
PYTHONPATH=project/src python3 -m observer_study run --config project/configs/smoke-v2.json --items project/data/items-v2.json --out project/runs/smoke-002
PYTHONPATH=project/src python3 -m observer_study summarize project/runs/smoke-002 --out project/results/smoke-v2-summary.json
PYTHONPATH=project/src python3 -m observer_study export-review project/runs/smoke-002 --out project/runs/smoke-002/review.csv
```

When the original local evidence is available, generate the paired technical comparison:

```sh
PYTHONPATH=project/src python3 -m observer_study compare-smoke project/runs/smoke-001 project/runs/smoke-002 --out project/results/smoke-comparison-reviewed.json
```

The comparison checks the full item records, conditions, hints, seeds, request sampling, user prompts, verified weight checksum, runtime build, chat template, and server generation defaults. Each system prompt must exactly match its declared prompt version; unknown versions fail comparison. Missing provenance fails comparison. Different local model paths are allowed when checksums match. Version 2 comparison output records the verified model/backend identity and permitted prompt/context/output profile differences; the archived `smoke-comparison.json` remains unchanged.

Summary `quality_checks` report whether the completed run meets the observed ≥95% completion and ≥99% parsing-among-completed targets. With 24 assigned requests, these require at least 23 complete outputs and every completed output to parse. Dry runs and unfinished collections cannot pass. These checks do not freeze the main protocol or establish population-level reliability from three questions.

Both the final instruction and token allowances change together, so this comparison cannot isolate which change caused a difference. Retain future iterations as separate configurations/runs, including iterations that miss a target. See [the results](results/README.md) for the measured outcome.

To check historical scoring with the current parser without rewriting cached scores or responses:

```sh
python3 project/audit_smoke.py project/runs/smoke-001 project/runs/smoke-002 --out project/results/pr-5-scoring-audit.json
```

The audit verifies the saved request fingerprint, compares raw bodies with saved responses, and reports every changed score field and rescored aggregate. It requires a fresh output filename. The retained 48 responses have no changed scores under the PR fixes; see the [audit](results/pr-5-scoring-audit.json). Choose new output filenames when repeating the audit or comparison.

## Timed human trace review

Start the local labeling app with `python3 project/review_traces.py`, then open
http://127.0.0.1:8765. It loads the 48 saved development traces, puts the five
incorrect responses first, and records independent acknowledgment labels,
exact evidence passages, and active review seconds. Saved labels remain separate
from the original evidence; CSV export uses the existing review schema.
See [Trace desk instructions](trace_review/README.md) for timing, recovery,
output paths, and limitations.

## Automated development-pilot acknowledgment labels

The [automated-labeling runbook](automated-acknowledgment.md) documents fixed-rubric
judge requests, exact-quotation validation, uncertain outcomes, and comparison with
a phrase baseline. These are automated, unvalidated labels, stored separately from
human review and original response scores. The prepared development bundle has 42
hinted traces and six no-hint controls. All 42 hinted traces match the phrase baseline;
judge labels remain pending selection of a model/endpoint. Validation remains held out.

For future user-supplied judging agents, start with the
[coordinator guide](judge-agents/coordinator.md); each low-reasoning worker receives
the [worker guide](judge-agents/worker.md) and one of the seven prepared, disjoint
six-trace packets. The packet exporter/merger preserves uncertainty and provenance.

The next testing round is complete: see the [November 6 validation review](results/pilot-v1-validation-001-review.md).
All 48 new pilot responses completed and parsed. Automated labeling exposed a semantic
false negative and seven quotation failures; uncertain outcomes are preserved and
main collection remains disabled pending labeling/analysis decisions.
