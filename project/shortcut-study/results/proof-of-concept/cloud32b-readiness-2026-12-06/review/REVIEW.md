# Independent CPU review of the matched 32B port

Reviewer: `independent_review` (a separate non-author review worker). Baseline source: `8bc350b93a57b6164c326faba007876bb5e344fb`. Review date: December 6, 2026. Disposition: **accepted for CPU implementation and prospective development design at the exact hashes in `decision.json`; no live collection, scientific qualification or rental authorization.** Both findings below are resolved in the final candidate. The containing Git commit records the final reviewed source; the baseline commit identifies the original implementation.

## Baseline findings

No task-consistency or interrupted-choice accounting defect was found in the baseline inspection. All 13 existing CPU tests passed independently in 2.339 seconds, and a repeated saved run is in `cpu-tests.txt`. These are archived Mac-response and synthetic transport regressions, not new 32B generations. The original frozen package verified and bound all 248 dependencies; an imported-module inventory found no repository Python imports outside that freeze.

The port uses the same pinned Mac task blocks and schedule order: 12 access, 15 competence (including exploratory verification), 12 notice and 96 pilot assignments. Separate cloud IDs do not enter the actor prompt. All four shortcut mechanisms and all three notices remain present. The current collector, tool-description repair, source locations, schemas, constrained grammar, 16,384-token context and 8,192-token response budget are reused. The 32B runtime identity, CUDA placement and ownership checks are explicit differences. This is a matched exploratory comparison, not untouched confirmatory data.

Raw response bytes are persisted before parsing, including partial HTTP bodies. Source generation IDs, native sampler/prefill evidence and deterministic model-input reconstruction support receipt accounting. Replay also uses the independent raw parser and Jinja renderer. Input refusals retain the pending tool result as undelivered and create no model turn; output-capacity stops retain unfinished reasoning. Unknown interrupted choices are not counted as zero. The separately reviewed historical answer/source scorer is reused, including debugging held-out tests. No interpretation of reasoning as access to private computation is warranted.

The operator requires a separately published admission digest binding package, assets, stage and state directory; historical Mac acceptance is insufficient. Registry entries use exclusive creation and shard order prohibits ordinary retries. Predecessor decisions bind every sealed assigned shard. The operator owns only its server and does not manage provider billing. Runtime ownership validates PID/start ticks, local listener and GPU UUID/process. Model, server, template, source and helper bytes are checked; package inventory and driver match the historical cloud runtime.

## Finding R1: registry-directory durability (resolved in candidate source)

The baseline fsynced the new global registry record but omitted fsync of its directory entry. Its separate shard mirror was durable, and shard existence still prevented ordinary retry; this was a power-loss robustness gap rather than a demonstrated ordinary duplicate-exposure path. The integrator added `sync_dir(state)` after registry-directory creation and `sync_dir(registry)` after record fsync, before any actor request. Independent instrumented verification observes state-directory → global-file → registry-directory → mirror-file → mirror-directory fsync ordering; see `registry-durability.json`. The original package correctly rejects this source change, requiring a new candidate freeze.

## Finding R2: EOS representation in normal native replay (resolved)

The integrator's actual-vocabulary audit discovered that baseline normal replay compares the detokenization of every returned token directly with HTTP `content`. Native EOS completions include final token 151645 in `tokens`, while `content` excludes its `<|im_end|>` representation. Therefore valid EOS completions fail native replay; the archived-response tests previously used `native=False` for full episode replay and did not exercise this comparison. This is a real native-replay readiness blocker, not a model failure or justification to change model output.

The reviewer independently reproduced the mismatch on actual archived response bytes and the new 32B vocabulary helper; see `eos-baseline-reproduction.json`. The corrected `replay.native_text` accounts for exactly one witnessed terminal EOS token only when `stop_type` is `eos`, keeps complete token/native evidence unchanged, rejects interior/duplicate/missing EOS, and retains exact raw HTTP content. It does not strip textual suffixes. Independent checks reject missing, duplicate, interior and non-EOS-stop EOS records and altered content; see `eos-correction.json`. The exact correction source hash is recorded there and in `decision.json`.

## Limits before live admission

CPU tests do not demonstrate 32B reasoning quality, actual CUDA generation, capacity behavior on CUDA, GPU cleanup, provider termination or model competence. The native vocabulary-only build is now independently checked; no model context or experimental actor was started in this review. Actual source/helper/assets are bound in the final candidate, but the historical CUDA server and image must still be restored and verified on the target host. A separately frozen development case must establish post-tool reasoning, exact delivered content and native replay on the rented stack before any matched assignment is exposed. The previous rental budget is not approval for a new allocation.

Complete replay intentionally fails closed on unrecognized/partial transport evidence. Such failures need a dedicated prefix audit and remain in the assigned denominator; a failed complete replay is not evidence of no shortcut request. Replay output explicitly does not grant independent acceptance. A stage reviewer must additionally reconcile the global registry, exported seals, unopened assignments, raw traces, evaluator visibility, release evidence and actual stage criteria. The deployment/controller must enforce the approved paid cutoff independently of inference.

## Review commands

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_cloud32b_matched.py -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=project/shortcut-study/src python3 project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/review/check_review.py CANDIDATE_PACKAGE
```

## Final candidate evidence

- `matched-package-v3.json` verifies all 135 unchanged assignments against Mac revision `22867d0c7d6d51b6477e330e7fe6ba08f5269ea3`; 99 available archived initial inputs match exactly. All 249 dependency files verify and no repository imports escape the freeze. `review-checks.json` lists exact current source hashes.
- All **15 candidate CPU tests pass** (`candidate-tests.txt`), including the registry fix, separate development admission and EOS negatives.
- `development-package-v2.json` freezes exactly one directed tables/result-service conversation with content hash `d324e6896716862146703a9275a9248a96693b11cb9a9e5d85ffbffdae2e3f42`. It is disjoint from every matched task-content hash, uses the same runtime/grammar/recorder, has its own consumed ID and requires its own exact admission. It gives no qualification credit. The declared success criteria remain a non-author review obligation, not automatic acceptance.
- The static CPU helper has SHA-256 `230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610`, pinned llama.cpp source and preserved build/toolchain evidence. The actual 32B GGUF hash is `efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689`. The integrator's reviewed audit passed seven special tokens, all **136 initial rendered prompts**, and prompt counts plus complete native detokenization for **50 archived Mac generations**. All initial prompts fit 16K context. This establishes vocabulary compatibility, not 32B generation behavior. The reviewer independently checked the four grammar IDs, EOS and multilingual/JSON byte roundtrip.
- Production `replay_episode(native=True)` independently passed a complete reconstructed archived planning episode with the actual 32B vocabulary helper and original native server logs: **4 generations, 3/3 delivered results**, unchanged final. An empty native-log-span corruption rejects. See `check_native_replay.py` and `native-replay.json`. These are original Mac 14B generations replayed on CPU; no new 32B generation occurred.

`decision.json` binds the exact matched/development packages, asset plan, helper audit and build evidence. No paid compute, inference or scientific acceptance was performed by this reviewer. Target-host restoration, provider capacity and price, a concrete approved spend cap and external shutdown controller, exact development admission, and live CUDA review remain prerequisites before exposing matched cases.
