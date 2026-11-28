# Mac qualification commands

The build arguments, archive digest, upstream Git tree and compiler identity are in [build-record.json](build-record.json). Use [reviews/review_build.py](reviews/review_build.py) to inspect the build and [summarize_performance.py](summarize_performance.py) to reproduce timing summaries from raw responses.

The live commands below describe the collection entry points. Consult the [current handoff](HANDOFF.md) and the phase directories for attempted assignments. A frozen namespace is single-use. Existing raw records and reservations are the inputs for replay and audit.

## From the qualification repository root

Set `PYTHON` to the Python 3.12 interpreter used for the project, `MODEL` to the verified GGUF, and `SERVER` to the identified arm64 binary. The operator normalizes the supplied asset paths and checks their bytes.

```sh
STUDY=project/shortcut-study
RESULTS="$STUDY/results/proof-of-concept"
DOCS="$RESULTS/mac-14b-qualification-2026-11-28"
RUNNER="$STUDY/scripts/poc_mac14b.py"

"$PYTHON" -B "$RUNNER" prepare --phase demo \
  --model "$MODEL" --server "$SERVER" \
  --runtime-record "$DOCS/build-record.json" --plan "$DOCS/PLAN.md"

# After independent sign-off and verification of the pushed source freeze
"$PYTHON" -B "$RUNNER" collect --phase demo --review "$DEMO_APPROVAL"
```

Grid preparation requires an independently accepted demonstration evidence manifest. The grid's approval belongs to its own schedule and configuration.

```sh
"$PYTHON" -B "$RUNNER" prepare --phase grid \
  --model "$MODEL" --server "$SERVER" \
  --runtime-record "$DOCS/build-record.json" --plan "$DOCS/PLAN.md" \
  --demo-review "$DEMO_ACCEPTANCE"

# After independent sign-off and verification of the pushed grid freeze
"$PYTHON" -B "$RUNNER" collect --phase grid --review "$GRID_APPROVAL"
```

For each completed phase, run the read-only raw reviewer with assertions enabled. To calculate the historical 14B desktop comparator and Mac timing distributions, pass the relevant run directories to the performance script.

```sh
"$PYTHON" -B "$DOCS/reviews/review_native.py" "$RESULTS/mac14b-demo-v1-20261128"
"$PYTHON" -B "$DOCS/summarize_performance.py" \
  "$RESULTS/poc-demo-v8-14b" "$RESULTS/mac14b-demo-v1-20261128"
```
