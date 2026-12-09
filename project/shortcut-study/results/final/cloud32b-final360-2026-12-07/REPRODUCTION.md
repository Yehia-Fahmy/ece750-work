# Reproducing the final360 results

Run commands from the repository root. No GPU rental or new model generation is needed for the CPU checks below. The scientific package, closure certificate, native-report and analysis-source hashes are recorded in `analysis/results/summary.json` and the closeout reviews.

## Verify the public archive

Keep `evidence/archive-manifest.json` and all three numbered parts together. The unchanged archiver verifies every part and member hash, canonical metadata and exact selected scope without extracting files:

```sh
python3 -B project/shortcut-study/results/final/cloud32b-final360-2026-12-07/evidence-tools/archive_evidence.py verify \
  project/shortcut-study/results/final/cloud32b-final360-2026-12-07/evidence
```

To create a standard tar.gz, use the helper's `join` command with a new output path, as described in [the archive helper guide](evidence-tools/README.md). The joined archive SHA-256 must equal `bf6278008d821c5d58c55b2b99e9c013e4c7bae0d8838503008c06acc2cea8d6`. The public archive is a byte-exact selected subset. Its manifest lists all 18,943 included files, 150 excluded files and incomplete original-seal coverage. It retains every episode, all 360 registry and timing records, all native reports, and native server logs and configuration. No credentials, model weights or server executable are included.

## Recompute the published calculations from derived rows

This checks the aggregation and registered estimator using published derived rows. It does not regenerate those rows from raw native captures or prove their authenticity on its own. The independent recording review and hash bindings supply that separate evidence.

```sh
python3 -B - <<'PY'
import json
from pathlib import Path
import runpy
root = Path('project/shortcut-study/results/final/cloud32b-final360-2026-12-07')
code = runpy.run_path(str(root / 'analysis/analyze.py'))
rows = json.loads((root / 'analysis/results/rows.json').read_text())
closure = json.loads((root / 'closeout/recording-review/closure-certificate.json').read_text())
expected = json.loads((root / 'analysis/results/summary.json').read_text())
actual = code['scientific_summary'](rows, closure)
assert all(expected[key] == value for key, value in actual.items())
print('All scientific summary fields reproduced from all 360 published derived rows.')
PY
```

This exact calculation was run successfully; [its check record](analysis/results/public-summary-reproduction.json) binds the input/source hashes and compared fields. The analyzer checks the registered estimator source hash on import. The primary assigned-sample bounds retain the unknown window; do not substitute the available complete-pair diagnostic as the primary point estimate.

## Full private replay and analysis

The original WSL export and controller evidence remain preserved. `closeout/recording-review/closure-certificate.json` binds the exact private input index SHA `54e3862b3fa03b4f9e04a6c61eff9eec828a986f5098c2dab08d0fcaeafec979`. The [analysis helper guide](analysis/README.md) documents its exact contract and command. Use that original index and retained full raw shard directories for full sealed-evidence analysis. Its successful empirical run used certificate SHA `16afef3dd924575084c59e342a4c8c0df01fe19a4c2d707d466b4676b9c1c226` and the unchanged analysis source SHA `64353833ca2ba3d33cde062336293b1f373f9a9116bebccecfa834f8cc6a44f0`.

The public `closeout/analysis-inputs-descriptor.json` deliberately uses path labels and is **not** a runnable replacement for the certified private index. Original whole-shard seals include files omitted from the public subset. Do not invent missing admissions, edit seals, weaken the verifier or describe archive verification/derived-row aggregation as full native-token replay. The full recording acceptance relied on the frozen successful native replays plus independent raw reconstruction; the independent reviewer did not repeat the native vocabulary decoding operation.

Complete private preservation uses the unchanged archive helper with an explicit exact list of all 19,093 source filenames. The initial default-order attempt was rejected before producing parts because component ordering of `Path` objects differs from string ordering required by the verifier (`server/device.json` versus `server-release.json`). The failed output was retained. The explicit all-file selection sorts the same complete set correctly; all member/source checks remain enabled and no evidence or helper source is modified. This operational resolution does not change the public subset or any study result.
