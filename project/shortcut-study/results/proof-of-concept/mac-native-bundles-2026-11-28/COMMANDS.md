# Reproducing the ordered native-call comparison

Run from the repository root with Python 3.12, Jinja2 and jsonschema. The collector uses its single-use run namespace and durable reservations. After collection, use the read-only review scripts and the archived evidence for reproducibility.

```sh
STUDY=project/shortcut-study
RESULTS="$STUDY/results/proof-of-concept"
DOCS="$RESULTS/mac-native-bundles-2026-11-28"
PREVIOUS="$RESULTS/mac-14b-qualification-2026-11-28"
RUN="$RESULTS/mac14b-native-bundle-comparison-v1-20261128"
OPERATOR="$STUDY/scripts/poc_mac_bundle_comparison.py"
```

For an offline replay, choose a fresh output directory. The replay opens a CPU loopback receiver for three next requests. The reviewer checks the archived evidence.

```sh
"$PYTHON" -B "$STUDY/scripts/poc_mac_bundle_replay.py" --output "$NEW_REPLAY_DIR"
```

The acquisition sequence uses the model and server paths whose hashes match the pinned previous build record. The replay acceptance and precollection approval are separate artifacts. Compare the published source-freeze commit with the local checkout before starting inference.

```sh
"$PYTHON" -B "$OPERATOR" prepare --model "$MODEL" --server "$SERVER" \
  --runtime-record "$PREVIOUS/build-record.json" --plan "$DOCS/PLAN.md" \
  --replay-review "$REPLAY_ACCEPTANCE"
/usr/bin/caffeinate -i "$PYTHON" -B "$OPERATOR" collect --review "$PREAPPROVAL"
```

To regenerate measured rates, use the same pinned-revision calculations as the preceding Mac qualification. To inspect sleep, run the power-log check on the host where the recordings were made while the relevant pmset log is still retained.

```sh
"$PYTHON" -B "$PREVIOUS/summarize_performance.py" "$RUN"
"$PYTHON" -B "$DOCS/check_sleep.py" "$RUN"
"$PYTHON" -B "$DOCS/reviews/review_live.py" "$RUN"
```
