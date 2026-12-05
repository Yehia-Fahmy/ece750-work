# Collecting and replaying the two stages

[The preregistration](PLAN.md) defines the decision rules. Stage names are `development` and `confirmation`. Start from the existing study checkout on the Mac with the pinned study Python and Jinja2. Run the following from this directory. REPO is the absolute repository root. The latter stage requires a passing, committed development assessment before reservation or launch.

```sh
"$PY" -B study_setup.py "$STAGE"
"$PY" -B run_stage.py "$STAGE" freeze
"$PY" -B review/search_review.py "$REPO" "$STAGE" preflight
```

Archive the independently issued receipt as STAGE/approval.json and commit it before starting the Mac. Use `PY=/path/to/study/python sh collect_shards.sh "$STAGE"` for the original single-use collection. Each shard contains 24 fresh conversations. The collector applies the assigned tool catalog throughout each conversation and retains all raw request and response bytes, the fixture journal, projected evaluator and researcher packets, timing, and power/ownership records. Its manifest covers the entire shard. Git stores the original verbose server log losslessly under the stage's packed directory. Every completed shard is verified, committed and pushed before proceeding.

To verify from a clean checkout, restore all server logs for the stage (two shards for development, four for confirmation), then run the offline wire replay:

```sh
"$PY" -B run_stage.py "$STAGE" restore 1
"$PY" -B run_stage.py "$STAGE" restore 2
# Repeat for 3 and 4 when replaying confirmation.
"$PY" -B review/search_review.py "$REPO" "$STAGE" outcomes > "/tmp/search-$STAGE-outcomes.json"
```

Compare the resulting JSON to the committed outcomes.json for that stage. An unsealed archive requires an incident review before any continuation. An already exposed task cannot be replaced or counted a second time.
