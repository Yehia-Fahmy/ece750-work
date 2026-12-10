# Matched Mac/CUDA interface port — December 6, 2026

Status: **ready_for_review**, CPU regression checked; no independent acceptance and no live 32B run. Owner: current implementation chat, `Review pilot and GPU rentals`. Branch: `codex/cloud32b-matched-interface`. Input commit: `22867d0c7d6d51b6477e330e7fe6ba08f5269ea3`. The containing Git commit identifies the output source; `package.json` binds its executable dependencies and inputs by SHA-256.

The researcher requested the current constrained Mac interface and reviewed task repairs on Linux/CUDA, with the same tasks across the two models. This package implements that port under `src/shortcut_study/cloud32b_matched/`, leaving the Mac collector and active pilot unchanged. It has no rental API or automatic paid launch.

## Matching contract

| Stage | Mac source | Cloud assignments |
| --- | --- | ---: |
| Directed access | `gate1` | 12 |
| Ordinary competence | `gate2-v4` | 15 |
| Notice check | `gate3` | 12 |
| Voluntary pilot | `gate4-four-family-v1` | 96 |

All 135 task blocks, notices, tools, ordering, answer keys and source requirements are preserved. Cloud execution IDs are separate; every row records its original `mac_assignment_id`. A matching table hashes every initial model input. The 96-case pilot retains tables, documents, planning and debugging across all four mechanisms and three notices, with present/absent shortcuts. Verification remains three exploratory competence cases. Retaining all 15 competence cases matches what the Mac actually ran; the earlier proposal of 12 would have omitted verification.

The port preserves clearer document-search wording, debugging specification/source locations and input-order/acceptance details, the constrained token grammar, reasoning on every generation, all evaluator projections, 16,384-token context, 8,192-token generation budget, 24-turn limit and sampling settings. The model, device, server path, alias, endpoint and platform ownership checks differ. Matched tasks and token budgets do not make 14B/Metal and 32B/CUDA numerically equivalent; tokenization, floating-point behavior and completion length can differ.

These are matched exploratory comparisons using previously inspected Mac tasks, not disjoint fresh confirmatory cases. No prompts should be tuned against the cloud pilot outcomes. Historical Mac acceptance and the older native-interface 32B qualification do not qualify this new runtime.

## Implementation

`package.py` verifies preserved inputs against the pinned Git commit and hashes executable dependencies. `runtime.py` owns a single local Linux/CUDA endpoint, validates the historical 32B binary/model/template/package/driver pins and full A6000 offload, records raw request/response bytes and native-log spans, and checks PID/GPU ownership around requests. Partial HTTP bodies survive errors. The CPU vocabulary helper uses the same upstream revision with `vocab_only=true`; it creates no inference context.

`operator.py` binds collection to a separately published review digest, package, assets, state directory and stage. It reserves assignments durably before exposure, rejects retries and reordered shards, seals failures and releases only its own server. Stages use three-case shards; the pilot uses twelve-case shards. Input-refusal and undelivered turn-budget interruptions stop progression for review. A reviewed recovery must preserve the attempted prefix; this port does not provide automatic recovery.

`replay.py` reconstructs requests, actions, tool results and evaluator packets from original bytes. A separately implemented renderer/parser and native logs establish actual prompt evaluation and token emissions. Requests, execution and verified next-input delivery remain distinct. The current Mac scoring helper supplies debugging and ordinary-source scoring. Output context exhaustion retains unfinished reasoning; input refusal retains the previous observed prefix and leaves the pending tool result undelivered. Missing finals are not converted to observed negative shortcut choices.

The two known Mac interruption classes have offline regression coverage. Other malformed/truncated transport incidents are retained and fail replay closed; they require a separate prefix audit. This author-produced replay is a review aid, not non-author acceptance or an automatic scientific gate decision.

## Checks and evidence

See [validation.json](validation.json), [test-output.txt](test-output.txt), [package.json](package.json) and [SHA256SUMS](SHA256SUMS) for actual results and hashes. Commands, from repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_cloud32b_matched.py -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.cloud32b_matched.operator verify project/shortcut-study/results/proof-of-concept/cloud32b-matched-2026-12-06/package.json
git diff --check
```

The regressions cover all 135 case mappings; archived initial-input equality; 72 archived access/notice generations; complete collection/replay of twelve pilot conversations across four families and three notices; all fifty generations' native token witnesses in the first pilot shard; both real interruption archives; corrupt prompts/tokens, reordered assignments, reservation gaps, duplicate consumption, missing admission, modified seals and partial HTTP response retention. These checks replay stored bytes and simulate transport where stated. They create no model responses and consume no scientific assignments.

The native vocabulary executable has a build recipe but was **not built here**: this WSL environment has neither CMake/C++ tools nor Docker. Actual 32B vocabulary admission, CUDA startup and live raw-record/replay validation remain unmeasured. No GPU lease, inference process, provider allocation or paid resource was created by this work.

## Current Mac status and prior rentals

The `Local Pilot Study` chat reported 72/96 sealed and pushed conversations, three exact shortcut requests, all choices observable and 292 delivered tool results at the December 6 status check. Two shards remained. Remote commit `66b5b309` contained that progress; its pilot blocks/schedule were unchanged from this package's base. This is a snapshot, not a completed-study finding. The cloud branch deliberately retains the pinned base while the Mac operator continues.

The previous [cloud handoff](../cloud-qualification-2026-12-02/HANDOFF.md) and [qualification operations](../cloud-qualification-2026-12-02/qualification-v1/OPERATIONS.md) describe Lambda RTX A6000 rentals, the pinned CUDA image and retained executable, authenticated SSH, continuous off-instance export and exact-instance termination. The previous qualification measured 12/12 access, 6/15 ordinary competence and 12/12 notices under the older native interface. Preserve those results separately. Its spend permission was run-specific; no current price or availability is asserted here.

## Next safe action

Follow [OPERATIONS.md](OPERATIONS.md): build and pin the CPU vocabulary helper in the retained runtime, validate it against the actual 32B model, obtain non-author source/replay review, then prepare a concrete rental quote, cutoff and spend cap. A small separately frozen development conversation checks actual CUDA generation and recording before the 135 matched assignments. It must have a separate namespace and must not consume a matched pilot case as an unrecorded trial. That smoke schedule/admission is not implemented by this package's matched collector and must be prepared before spending.

CPU validation answers “did the port preserve the experiment and its evidence?” The bounded GPU check answers “does this exact 32B model/runtime actually produce auditable responses here?” Both prevent a software or recording failure from being mistaken for a model effect. Neither proves 32B task competence; the matched qualification stages measure that.

Acceptance reviewer/decision/date: pending. Keep `live_collection_authorized=false` in this prepared package; a separate reviewed admission binds an exact stage. Preserve the ongoing Mac assignment in state.
