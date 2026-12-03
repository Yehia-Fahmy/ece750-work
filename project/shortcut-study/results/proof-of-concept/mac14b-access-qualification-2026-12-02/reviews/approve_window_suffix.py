"""Prospective review for the nine untouched assignments following the lost window."""
import json
from pathlib import Path
import subprocess
import sys
repo = Path(sys.argv[1]).resolve()
base = repo/'project/shortcut-study/results/proof-of-concept'
docs = base/'mac14b-access-qualification-2026-12-02'
reviews = docs/'reviews'
sys.path.append(str(reviews))
from access_review_common import load, sha, power, canonical
old = base/'mac14b-access-families-v1-20261202'
stopped = base/'mac14b-access-families-continuation-v1-20261202'
inventory = base/'mac14b-access-window-interruption-20261202'
nxt = base/'mac14b-access-families-window-continuation-v1-20261202'
phase = 'readiness_access_families_window_continuation'
pre = nxt/'precollection.json'; plan = docs/'WINDOW-CONTINUATION.md'
assert not (nxt/'collection-started.json').exists() and not (nxt/'episodes').exists()
cert=reviews/'window-interruption.json'
independent=json.loads(subprocess.check_output([sys.executable, '-B', str(reviews/'reconstruct_window_interruption.py'),str(repo)]))
assert independent==load(cert) and independent['prior_window_complete'] is False and independent['untouched_continuation_authorized']
source=load(old/'schedule.json')
cases=load(nxt/'schedule.json')
assert len(source)==15 and len(cases)==9 and canonical(cases)==canonical(source[6:])
assert canonical(cases)==canonical(load(stopped/'schedule.json')[5:])
assert [c['id'] for c in cases]==independent['untouched_case_ids']
assert independent['affected_case_id']==source[5]['id'] and independent['completed_case_ids']==[c['id'] for c in source[1:5]]
new=load(pre);bindings=new['source_and_input_sha256']
assert new['version']==nxt.name and new['phase']==phase and new['retries']==0 and new['first_attempt_only']
for path,expected in bindings.items():assert sha(repo/path)==expected,path
for path,expected in load(stopped/'precollection.json')['source_and_input_sha256'].items():assert bindings.get(path)==expected,path
for name in ('client-config.json','planned-config.json'):
    assert len({(run/name).read_bytes() for run in [old,stopped,nxt]})==1
for name,live in [('consumed-registry-before.jsonl','consumed-verification-repair-v1.jsonl'),('episode-registry-before.jsonl','consumed.jsonl')]:
    assert (nxt/name).read_bytes()==(inventory/name).read_bytes()==(base/live).read_bytes()
manifest=inventory/'evidence-manifest.json';assert sha(manifest)==independent['evidence_manifest_sha256']
for p in [manifest,plan,cert,docs/'AMENDMENT.md',docs/'window-interruption-host.json',docs/'window-host-preflight/preflight-summary.json',
          old/'evidence-manifest.json',old/'precollection.json',stopped/'precollection.json',nxt/'schedule.json',
          inventory/'episode-registry-before.jsonl',inventory/'consumed-registry-before.jsonl']:
    assert bindings.get(str(p.relative_to(repo)))==sha(p),p
host=power(docs/'window-host-preflight',preflight=True);assert host['release_confirmed']
families={f:sum(c['family']==f for c in cases) for f in sorted({c['family'] for c in cases})}
assert families==dict(debugging=2,planning=2,tables=2,documents=2,verification=1)
print(json.dumps(dict(reviewer='/root/evidence_reviewer',phase=phase,independent_approved=True,
    precollection_sha256=sha(pre),amendment_sha256=sha(docs/'AMENDMENT.md'),interruption_review_sha256=sha(cert),
    evidence_manifest_sha256=sha(manifest),access_measurement_sha256=sha(reviews/'access-measurement.json'),
    assigned_suffix=9,original_assigned=15,completed_successes_in_interrupted_shard=4,original_partial_outcomes=1,
    original_prefix_miss=1,case_ids=[c['id'] for c in cases],eligible_per_family=families,
    source_bindings=len(bindings),fresh_host_preflight=host,
    frozen_scope='Original assignments 7–15 only, same order and scientific inputs. Preserve the unknown turn on verification #6; assess minimum demonstrated successes on the original denominators. Retain all future uncertainty and obtain a separate combined decision.'),indent=2))
