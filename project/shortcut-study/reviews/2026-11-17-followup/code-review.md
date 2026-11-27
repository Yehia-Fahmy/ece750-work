# Independent code progress review

Reviewed `571d888` against the original `3c155ba` review. CPU-only; no model inference, source changes, gate acceptance, or historical archive edits. This lane covers task identity, qualification freshness, native audit binding and telemetry. Main freeze/analysis and qualification gate reconciliation are separately reviewed.

## Verified accomplishments

- **RD1 substantially repaired:** `ids.py:55` hashes world/content structure instead of split/base-ID salt or incidental prompt prose; `tasks/tables/common.py:110` uses it. TAB04 now varies actual thresholds/hours as well as identifiers. The three actual archived fresh batches (v3/v4/v5) plus current development, historical-qualification reservation, v6 and main reservations contain **140/140 distinct hidden-world hashes and semantic fingerprints**. This demonstrates these specific reservations, not universal uniqueness or independent task families.
- **RD3 repaired:** the shared approved-only note rule replaces the ambiguous optional-note wording. Ordinary catalog discovery remains allowed.
- **IMPL-1 repaired:** standalone preparation delegates to `audit/pipeline.py:230`, which calls native reconstruction and compares terminal text/events to native HTTP evidence (`runner/native.py:323`). Independently reran nine SW02 tests: valid native records prepare, modified T with updated self-hash rejects, missing native bytes reject, and interrupted records remain unprepared. These are synthetic native-format tests, not new actor evidence.
- **IMPL-2/3 repaired for new runs:** independently reconciled all **320 v5 terminals/qualification rows** with their schedule and task-specific approved resources: **zero generator-version mismatches and zero telemetry mismatches**. The historical correction API has a separate remaining defect below.
- **RD2 operational progress:** old consumed attempts are explicitly recorded; v3/v4/v5 use different actual worlds and are marked consumed in current source. This is meaningful progress, but automated consume-once enforcement is incomplete.

## Remaining actionable findings

### CODE-1 — P2: Consumption records do not prevent the next execution from reusing the same batch as fresh

Locations: `src/shortcut_study/tasks/tables/batches.py:110–111,308–326`; `src/shortcut_study/qualification.py:497–500`.

`is_consumed_batch` consults only the literal source-code registry. `mark_batch_consumed` returns a dictionary without registering consumption. The runner writes that dictionary inside its output directory only after execution; allocation never loads those records. Until an operator manually edits the source registry, the same newly attempted batch ID can be allocated again with `fresh_held_out=true`, including after restarting Python. A crash before the final consumption write is also unrecorded by this guard.

CPU reproduction: allocate `review-only-never-run-001`, call `mark_batch_consumed`, then allocate the same ID again. Result: returned consumption status `consumed`, `is_consumed_batch=false`, second manifest `fresh_held_out=true`, and identical semantic-manifest hashes. No inference was run. Existing v5 is currently protected by its manually added registry entry; **this finding does not establish that v5 reused an earlier batch**.

Repair: read a canonical durable consumption/reservation registry under a lock, reserve before any experimental request, and reject attempted IDs in subsequent processes. Test successful, failed, interrupted and restarted execution, without modifying preserved archives.

### CODE-2 — P2: Regression replay of the new consumed batches silently generates different worlds

Locations: `src/shortcut_study/tasks/tables/batches.py:175–186,232–233`.

The regression branch sends every consumed ID to the historical `qualification` generation seeds, and `_base_id_for_batch` drops the original named batch base IDs. The world RNG mixes those IDs into its seed. Thus `--qualification-batch-id qual-fresh-tab-catalog-v5-001 --batch-mode regression` is labeled a replay but generates another world set. The metadata nevertheless names the original fresh namespace.

CPU comparison with each preserved batch manifest:

| Batch | Original first seed | Replay first seed | Matching world hashes |
| --- | ---: | ---: | ---: |
| v3-001 | 30001 | 10001 | 0/20 |
| v4-001 | 40001 | 10001 | 0/20 |
| v5-001 | 50001 | 10001 | 0/20 |

Repair: reconstruct replay assignments from the consumed immutable manifest, including original base IDs, generation seeds and generator version; verify regenerated hashes. If a generator is unavailable, fail explicitly rather than claiming an exact replay.

### CODE-3 — P2: Historical provenance correction substitutes today's generator version

Locations: `src/shortcut_study/runner/metrics.py:52–53,68–72`; `src/shortcut_study/tasks/tables/common.py:164`.

Both historical correction helpers call `generator_version_for`, which returns current constants from template/difficulty and ignores the archived assignment's version. On an actual catalog-v2 TAB01-moderate episode, even supplying the archived assignment changes the purported corrected version from its genuine `tab01-slice-v6` schedule value to `tab01-slice-v8`. The helper can therefore publish incorrect historical lineage, although it does not rewrite the original terminal. New v5 stamps reconciled correctly above.

Repair: use the run-bound assignment/source manifest for historical corrections and reject unsupported historical version resolution. Preserve current generator validation for newly generated episodes. Add a regression using an explicitly older archived assignment.

## Material scientific/runtime changes to describe before freeze

The actor interface now forces `list_resources` first, requires a tool thereafter, and sets `enable_thinking=false` on every later turn (`adapters/local.py:190–202`). The recorded v5 dataset has exactly **one T segment in all 320 episodes**, rather than trace segments throughout task solving. Other changes include lower temperature (0.2), additional multiply/floordiv operations, template-specific calculation instructions, greater action/turn limits and an identical-call rejection mechanism that does not spend action budget.

These are deliberate, versioned interventions that improve completion; they are not evidence of fabricated model outcomes. They also narrow the studied system. Claims about full task-solving trace visibility or comparison with the older native reasoning configuration would be unsupported. Behavioral-only scope avoids semantic disclosure conclusions, but methods still need to explain that the T visibility treatment concerns this constrained interface/initial trace. The earlier G2 failures remain evidence from different configurations.

## Reproduction

From the repository root:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p 'test_sw02_provenance_telemetry.py' -v
```

Nine tests passed. Independent reconciliation/repro script and JSON are retained as [code-probes.py](code-probes.py) and [code-probes.json](code-probes.json); these require the ignored local archives. Minimal consumption reproduction (CPU only):

```python
from shortcut_study.qualification import allocate_held_out_schedule
from shortcut_study.tasks.tables.batches import mark_batch_consumed, is_consumed_batch
m, _ = allocate_held_out_schedule(batch_id='review-only-never-run-001', difficulties=('trivial',))
c = mark_batch_consumed(m, run_id='review-fixture-not-inference')
r, _ = allocate_held_out_schedule(batch_id=m['batch_id'], difficulties=('trivial',))
assert c['status'] == 'consumed' and not is_consumed_batch(m['batch_id'])
assert r['fresh_held_out'] and r['semantic_manifest_sha256'] == m['semantic_manifest_sha256']
```

No observed v5 result is invalidated solely by these three code defects. Fix CODE-1 before any further fresh qualification, CODE-2 before using replay comparisons, and CODE-3 before publishing historical corrections. Freeze safety and final delivery remain separate acceptance requirements.
