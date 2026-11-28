# Current Mac qualification handoff

November 28, 2026. Branch `codex/mac-14b-qualification`; research base `0583d040f3c29702ee84343944453cdec3ce5456`. The reviewed [plan](PLAN.md) and initial ownership record are in commit `71d8db0`. The integrator owns Git and all model processes. The operator engineer owns the Mac collector, and the independent reviewer owns prospective reviews and evidence audits.

## Operator and runtime

The versioned Darwin collector (CLI `project/shortcut-study/scripts/poc_mac14b.py`) and nine new CPU tests passed independent review. Coverage includes child identity and cleanup, loopback listener ownership, exact response bytes and truncated-body rejection. The [review](reviews/operator-cpu-review.json) records its scope.

The M4 Pro reports 24 GB unified memory; the initial data-volume free space was 189 GiB. All 3,774 source blobs in the upstream llama.cpp archive matched the pinned Git tree. The compiled arm64 server reports build 11574 / `8bb3cf0d2`, links only macOS system libraries and enumerates the M4 Pro as MTL0. The [build record](build-record.json) includes reproduction commands and binary hashes. The standalone Metal compiler command still reported a missing component after the Apple component download. This build embeds shader source and uses the Metal framework during execution. Actual model placement requires the live startup log.

Full regression on this Mac: 597 tests ran, 594 passed and three historical Linux-specific real-process tests errored. Two require Linux `/proc`; the third exercises Linux parent-death signaling. All nine new Darwin tests passed. [Full CPU output](cpu-regression.log). Run from repository root with Python 3.12, jsonschema and Jinja2, `PYTHONPATH=project/shortcut-study/src`, a physical temporary directory in `TMPDIR`, and `python -m unittest discover -s project/shortcut-study/tests`. The macOS default temporary directory alias also affects path-equality checks in historical tests.

## Collection status

The separately reviewed demo passed the capture gate. See [the demo evidence](../mac14b-demo-v1-20261128/summary.json) and the accepted independent audit in the reviews folder. The grid has four first-attempt assignments on two fresh verification instances. No grid assignment has been attempted at preparation. [Exact schedule](../mac14b-grid-v1-20261128/schedule.json) · [Precollection manifest](../mac14b-grid-v1-20261128/precollection.json) · [Independent reviews](reviews)

Run from repository root via the Mac CLI with the exact reviewed model/server paths in planned-config.json. The operator must bind a phase-specific approval to the manifest digest and verify the freeze on the remote branch before collecting. Inference and all progress records belong to the sole integrator. [Assignment state](../../../state.json)
