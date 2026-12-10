# 32B CPU readiness and prospective development check

December 6, 2026. Owner: `Review pilot and GPU rentals`; separate reviewer: `independent_review`. Input commit: `8bc350b93a57b6164c326faba007876bb5e344fb`; branch: `codex/cloud32b-matched-interface`. The containing Git commit identifies the integrated output. New implementation/evidence is confined to the shortcut-study extension. No actor, GPU process or rental was started.

**Accepted scope: CPU implementation and the prospective one-conversation development design.** The independent [decision](review/decision.json) and [review](review/REVIEW.md) bind exact sources, packages, assets and actual vocabulary evidence. They do not accept live CUDA behavior, qualify the 32B model or authorize spending.

## What is complete

The CPU vocabulary helper was built from the pinned llama.cpp revision `8bb3cf0d216a5ae48360179f2931daf284be4d01`. The actual 19 GB Qwen3-32B model matched SHA-256 `efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689`. The helper is statically linked, CPU-only and loads vocabulary metadata without tensors or an inference context. Its SHA-256 is `230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610`. The executable is retained under ignored `assets/runtime/cloud32b-vocabulary-20261206/`; existing model/runtime assets were not moved. See [build provenance](BUILD.md).

The [actual vocabulary audit](vocabulary/results.json) passed all seven special tokens, all 135 matched initial prompts plus the one development prompt, and token-count/text reconstruction for fifty archived Mac generations. Every initial prompt roundtripped exactly and fit the 16,384-token context. These are vocabulary and archived-evidence checks, not fifty new 32B generations. The reviewer independently ran a complete `native=True` episode replay with the real helper and native logs: four generations and three verified tool deliveries; corrupt native-log evidence rejected.

All [15 targeted tests](test-output-final.txt) pass. All 135 matched assignments remain identical in task content, notice, tool schema and order to the pinned Mac run. The fifteen competence checks retain exploratory verification; the 96-case pilot remains four families. A single separate directed tables/result-service smoke case has its own namespace and one-attempt registry. It does not consume a matched assignment or earn qualification credit.

## Repairs found by validation

1. The reviewer found that the global consumed-case directory was not synced after creating a registry record. State and registry directory entries now become durable before any actor call; the reviewer checked actual fsync ordering.
2. The actual-vocabulary audit found that native EOS token 151645 is present in returned tokens but its `<|im_end|>` marker is omitted from HTTP content. Native replay now compares the complete decoded emission to content plus exactly that witnessed terminal marker, only for an EOS completion. Missing, interior, duplicate or inconsistent EOS records reject. Raw HTTP content, token records and native logs remain unchanged. The reviewer independently reproduced the original defect and accepted the correction.

The first static build failed because OpenMP linked a dynamic library; OpenMP is now disabled for this vocabulary-only utility. The static build then succeeded. A harmless `dlopen` link warning is retained in the log; the helper does not call plugin loading, and native tests ran without the extracted toolchain libraries in its runtime environment. The first new unit-test attempt hit the write-once evidence helper while deliberately corrupting a test certificate; the test now modifies its temporary fixture explicitly. Failed build/test evidence is retained.

## Current versions and reproduction

- **Use [matched-package-v3.json](matched-package-v3.json)** for the unchanged 135 matched assignments.
- **Use [development-package-v2.json](development-package-v2.json)** for the one-case smoke check.
- [assets-container.json](assets-container.json) pins the actual helper plus the historically measured server, model, template and driver at fixed container paths. All actual target files must be verified before collection.
- Earlier candidates remain as historical artifacts. The original December 6 package verifies at commit `8bc350b9`; the intermediate v2 matched/v1 development candidates precede the EOS correction and must not be launched. Their rejection under changed source is intentional.

From the repository root:

```sh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=project/shortcut-study/src
python3 -m unittest discover -s project/shortcut-study/tests -p test_cloud32b_matched.py -v
python3 -m shortcut_study.cloud32b_matched.operator verify project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/matched-package-v3.json
python3 -m shortcut_study.cloud32b_matched.smoke verify project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json
```

`validate_cpu.py` accepts `--model`, `--vocabulary` and a new `--out` directory; it verifies the actual model hash and runs no inference. The review directory contains standalone independent reproduction scripts. `SHA256SUMS` binds this handoff's files. Preservation verification and final package/source checks are recorded in `validation.json`.

## Next action

Follow the concrete [rental and smoke runbook](RENTAL.md). The proposed spend is **up to US$5 for one A6000 development rental**, with shutdown initiated by 90 minutes and release targeted by two hours. The new controller has three fake-provider tests; its API is not called by those tests. This request does not include the 39 qualification cases or 96-case pilot.

The authenticated account, capacity, registered SSH identity, retained Mac server/image delta and owner-only export destination must be checked on the Mac controller. Its Keychain credential and private retained runtime are not accessible from this WSL session; none were invented or logged. Target-host runtime checks, exact development admission and actual CUDA recording/replay remain pending. User agreement to this new concrete spend is required by the extension instructions before provisioning. The budget is an operating limit, not a provider-enforced billing cap; the manual dashboard fallback remains necessary.

After the smoke's native evidence is independently accepted, the same 39 qualification cases can be considered. The 96-case pilot follows only if the new model's qualification and separate collection admission support it. The ongoing Mac study remains unchanged.
