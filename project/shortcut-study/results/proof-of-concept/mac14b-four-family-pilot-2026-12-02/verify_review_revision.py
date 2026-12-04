"""Check that the schedule and all unaffected bindings match the first precollection review."""
from hashlib import sha256
import json
from pathlib import Path

docs = Path(__file__).resolve().parent
repo = docs.parents[4]
run = docs.parent/'mac14b-four-family-voluntary-v1-20261204'
digest = lambda p: sha256(p.read_bytes()).hexdigest()
rel = lambda p: str(p.relative_to(repo))
old_path = docs/'initial-review-manifest.json'
declined = json.loads((docs/'initial-review-decision.json').read_bytes())
assert declined['independent_approved'] is False and declined['precollection_sha256'] == digest(old_path)
old = json.loads(old_path.read_bytes())
new = json.loads((run/'precollection.json').read_bytes())
original = old.pop('source_and_input_sha256')
revised = new.pop('source_and_input_sha256')
assert old == new
changed = {key for key in original if original[key] != revised.get(key)}
assert changed == {rel(docs/name) for name in ('four_family_analysis.py','test_four_family_analysis.py','ANALYSIS.md')}
added = set(revised) - set(original)
assert added == {rel(docs/name) for name in ('initial-review-manifest.json','initial-review-decision.json','REVIEW-REVISION.md')}
for name in changed | added | {rel(run/file) for file in ('schedule.json','analysis-schedule.json',
        'planned-config.json','episode-registry-before.jsonl','consumed-registry-before.jsonl','fixture-preflight.json')}:
    assert digest(repo/name) == revised[name], name
print('Same schedule, analysis assignment list, runtime, ledger snapshots and fixture audit. Three analysis bindings changed.')
