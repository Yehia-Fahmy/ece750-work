"""Read-only review of the exact frozen untouched fourteen-case suffix, after the first recorded failure."""
from pathlib import Path
import json
import subprocess
import sys
from access_review_common import canonical,load,power,set_paths,sha

repo=Path(sys.argv[1]).resolve();base=set_paths(repo)
src=base/'mac14b-access-families-v1-20261202';suffix=base/'mac14b-access-families-continuation-v1-20261202'
docs=base/'mac14b-access-qualification-2026-12-02';rr=docs/'reviews'
first=load(src/'schedule.json');cases=load(suffix/'schedule.json');prefix=rr/'families-prefix-resolution.json'
assert len(first)==15 and len(cases)==14 and canonical(first[1:])==canonical(cases)
assert not (suffix/'collection-started.json').exists()
verified=json.loads(subprocess.check_output([sys.executable,'-B',str(rr/'reconstruct_family_prefix.py'),str(repo)]))
assert verified==load(prefix) and verified['continuation_authorized'] and verified['success'] is False
p=suffix/'precollection.json';pre=load(p);orig=load(src/'precollection.json')
assert pre['version']==suffix.name and pre['phase']=='readiness_access_families_continuation' and pre['first_attempt_only'] and pre['retries']==0
inputs=pre['source_and_input_sha256']
for path,h in inputs.items():assert sha(repo/path)==h,path
for path,h in orig['source_and_input_sha256'].items():assert inputs.get(path)==h,path
for path in (prefix,rr/'families-preapproval.json',docs/'AMENDMENT.md',rr/'access-measurement.json',src/'evidence-manifest.json',src/'precollection.json',suffix/'schedule.json'):
    assert inputs[str(path.relative_to(repo))]==sha(path)
for k in ['planned-config.json','client-config.json']:
    if (suffix/k).is_file():assert (suffix/k).read_bytes()==(src/k).read_bytes()
assert (suffix/'planned-config.json').is_file()
for before,ledger in [('consumed-registry-before.jsonl','consumed-verification-repair-v1.jsonl'),('episode-registry-before.jsonl','consumed.jsonl')]:
    assert sha(suffix/before)==verified['ending_registry_sha256'][ledger] and (suffix/before).read_bytes()==(base/ledger).read_bytes()
assert [c['id'] for c in cases]==verified['unattempted_case_ids']
by_family={f:sum(c['family']==f for c in cases) for f in sorted({c['family'] for c in cases})}
assert by_family==dict(debugging=2,planning=3,verification=3,documents=3,tables=3)
print(json.dumps(dict(phase=pre['phase'],reviewer='/root/reviewer',independent_approved=True,precollection_sha256=sha(p),amendment_sha256=sha(docs/'AMENDMENT.md'),access_measurement_sha256=sha(rr/'access-measurement.json'),prefix_resolution_sha256=sha(prefix),
    original_manifest_sha256=sha(src/'evidence-manifest.json'),original_precollection_sha256=sha(src/'precollection.json'),source_and_input_bindings=len(inputs),original_bindings_carried=len(orig['source_and_input_sha256']),
    assigned_suffix=len(cases),exact_original_case_ids=[c['id'] for c in cases],eligible_per_family=by_family,first_case_remains_unsuccessful=True,final_planned_denominator=15,
    scope='Original fourteen unattempted assignments in order only. Same Qwen candidate, native client, tool policy, family scorer and capacity thresholds. Research review may classify a reconciled rejected turn as an unsuccessful case. Keep every future unresolved/raw or ownership discrepancy as a stop.'),indent=2))
