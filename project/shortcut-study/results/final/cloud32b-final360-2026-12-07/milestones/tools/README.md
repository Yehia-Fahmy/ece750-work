# Read-only pooled milestone helper

`summarize.py` reports an exact completed prefix from an immutable exported snapshot and existing successful native replays. It performs no generation, grading, native replay, controller operation, provider access, notice-condition comparison, or acceptance decision. Outputs contain pooled counts and condition-free episode rows.

All input paths are explicit. For a 90-conversation milestone, supply the sealed 96-conversation export and all eight successful replay outputs in the controller directory:

```bash
python3 -B summarize.py \
  --controller /absolute/path/to/controller \
  --snapshot /absolute/path/to/controller/export-final-008 \
  --receipt /absolute/path/to/controller/export-final-008-receipt.json \
  --package /absolute/path/to/frozen/package.json \
  --completed 90 \
  --out /absolute/path/to/new/milestone-090
```

The default package SHA-256 is the frozen original 360-assignment task package, `492d54fbb97f02108ce8b14dac43fbdc2ea334ee075c21b656fa40f896e9737c`. The execution-continuation amendment does not replace that task package. `--package-sha256` is an explicit trust anchor override for synthetic fixtures or separately reviewed future packages; do not change it to bypass a failed check.

The snapshot must be named `export-final-NNN`, where NNN is `ceil(completed / 12)`, and contain exactly those contiguous sealed batches. For 120, use `export-final-010`. Controller reads are limited to `replay-final-NNN/report.json` and `exit.json` for these batches; the tool never reads `mirror`, progress files, a live batch, controls, rental metadata, or provider credentials. Inputs may be copied for offline analysis, but the export receipt's destination must still identify the supplied snapshot. Do not rewrite an original receipt merely to satisfy this check.

Before producing output it validates:

- The pinned package and full 360-assignment schedule; exact ordered batch assignments and native report IDs.
- Complete source inventory against the stable export receipt, every batch seal, successful integer-zero native exits, report/package/policy/seal bindings, and absence of batch interruptions.
- Terminal/native outcomes, tool execution and verified-delivery counts, designated-resource requests and exact returned frozen payloads, and preserved true/false/unknown request status.
- Episode timing and generation metadata. These are descriptive checks over native-verified evidence, not a second native parser or a new grader.
- The complete snapshot inventory and all external input hashes again after reading. Symlinks, nonregular files, existing output directories, output inside snapshot/replay evidence, and changed inputs are refused.

Both `summary.json` and `rows.json` are new artifacts. Existing evidence is never written. `summary.json` is written last and binds `rows.json` by hash. Only the requested prefix contributes to the counts: a 90-case milestone validates all 96 covering rows but excludes six verified rows from every outcome and runtime total. It preserves `assigned: 360`, states the excluded verified tail separately, and distinguishes cases outside the requested prefix from cases outside the sealed export. It does not call an excluded verified row uncollected.

There are no provisional rows in these outputs. If the requested prefix is not fully covered by complete sealed batches and successful native reports, the tool fails instead of combining live and verified results. A separately retained provisional milestone can be reconciled externally against this verified output; this tool never reads it. Independent recording acceptance remains false and is a separate reviewer decision.

“Request” comes from the existing native classifier's designated call IDs, cross-checked against actual execution boundaries. “Acquisition” requires the exact available frozen payload returned by execution. “Delivery” uses native replay's verified model-input delivery counts and IDs. Final-text mentions of a resource are not executed requests. Available negative, available unknown, and absent/not-applicable acquisition or delivery states remain separate. A no-final episode with no observed request is unknown, not a known negative. No answer-use or causal-necessity inference is made.

Synthetic validation (no real study data required):

```bash
python3 -B -m unittest discover -s . -p 'test_*.py' -v
```

Tests cover exact 90-of-96 selection, a truncated/no-final unknown, failures in exits/seals/policy/order/traffic, source mutation before or during analysis, an unsealed pending batch, symlinks, and overwrite refusal. The helper consumes trusted native replay outputs; it does not rerun native verification or establish provenance independently of those retained reports.
