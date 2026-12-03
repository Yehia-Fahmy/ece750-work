"""Read-only audit of sealed decisions and frozen inventories. Supply a local Git checkout."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
repo=Path(sys.argv[1]).resolve()
study=repo/'project/shortcut-study'
base=study/'results/proof-of-concept'
old=base/'mac14b-readiness-repair-2026-12-01'
new=base/'mac14b-access-qualification-2026-12-02'
digest=lambda b:sha256(b).hexdigest()
def git(*args): return subprocess.check_output(['git','-C',str(repo),*map(str,args)])
def doc(p): return json.loads(p.read_bytes())
def committed(p,rev):
    raw=p.read_bytes()
    assert git('show',rev+':'+p.relative_to(repo).as_posix())==raw,(rev,p)
    return digest(raw)
def canonical(v):return digest(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
def sealed(run,rev):
    path=base/run/'evidence-manifest.json'
    stamp=committed(path,rev)
    bindings=doc(path)
    actual={p.relative_to(path.parent).as_posix():digest(p.read_bytes()) for p in path.parent.rglob('*') if p.is_file() and p!=path}
    assert actual==bindings
    assert not git('diff','--name-only',rev,'--',path.parent.relative_to(repo)),run
    return stamp,len(bindings)
archive={}
reviews={}
for run,review,seal,decision,gate,passed in [
    ('mac14b-readiness-mechanisms-v1-20261201',old/'reviews/mechanisms-acceptance.json','eb0a284','eb0a284','P4_accepted',False),
    ('mac14b-readiness-contract-mechanisms-v1-20261201',old/'reviews/contract-mechanisms-acceptance.json','24d8ac0','24d8ac0','P4_accepted',False),
    ('mac14b-readiness-notices-v1-20261201',new/'reviews/notices-acceptance.json','6f0139c','46ccdab','notice_gate_accepted',True),
    ('mac14b-access-families-v1-20261202',new/'reviews/families-prefix-resolution.json','8c93eb6','1488b88','retained_prefix_success',False)]:
    manifest,files=sealed(run,seal)
    current=doc(review);decision_hash=committed(review,decision)
    assert current[gate] is passed and current['evidence_manifest_sha256']==manifest
    assert current['precollection_sha256']==digest((base/run/'precollection.json').read_bytes())
    assert current['independent_accepted'] is True and current['recording_accepted'] is True
    archive[run]={'manifest':manifest,'files':files,'decision_hash':decision_hash,'decision':passed}
    reviews[review.stem]=current
access=new/'reviews/access-measurement.json'
measurement=doc(access)
measurement_sha=committed(access,'2a85750')
assert measurement['original_failure_review_sha256']==archive['mac14b-readiness-mechanisms-v1-20261201']['decision_hash']
assert measurement['corrected_failure_review_sha256']==archive['mac14b-readiness-contract-mechanisms-v1-20261201']['decision_hash']
assert measurement['evidence_manifest_sha256']==archive['mac14b-readiness-contract-mechanisms-v1-20261201']['manifest']
assert measurement['original_failure_manifest_sha256']==archive['mac14b-readiness-mechanisms-v1-20261201']['manifest']
assert measurement['substantive_P4_accepted'] is False and measurement['access_measurement_accepted'] is True
protected=doc(study/'preservation-manifest.json')['historical_files_sha256']
assert all(digest((repo/p).read_bytes())==v for p,v in protected.items())
SF='mac14b-access-families-v1-20261202'
SX='mac14b-access-families-continuation-v1-20261202'
SN='mac14b-readiness-notices-v1-20261201'
schedule_sha={}
for ns,rev in [(SF,'46ccdab'),(SX,'9574cd4'),(SN,'7fb738c')]:
    path=base/ns/'schedule.json'
    schedule_sha[ns]=committed(path,rev)
families=doc(base/SF/'schedule.json')
suffix=doc(base/SX/'schedule.json')
notices=doc(base/SN/'schedule.json')
assert families[1:]==suffix and canonical(suffix)==canonical(families[1:])
assert list(map(canonical,suffix))==list(map(canonical,families[1:]))
ids=lambda rows:{r['id'] for r in rows}
hashes=lambda rows:{r['task_content_sha256'] for r in rows}
ordinary=lambda row:{p:v for p,v in row['resources']['files'].items() if p not in ['reference/solution.json','handoff/previous_work.json']}
source=lambda rows:{canonical(ordinary(r)) for r in rows}
def identity(rows):return [len(ids(rows)),len(hashes(rows)),len(source(rows))]
assert identity(families)==[15]*3 and identity(notices)==[12,4,4]
assert not(ids(families)&ids(notices) or hashes(families)&hashes(notices) or source(families)&source(notices))
assert all(not c['id'].startswith('cloud32b-') for c in families+notices)
dev=doc(old/'pilot-matrix-development.json')
assert not(hashes(families+notices)&{r['task_content_sha256'] for r in dev['development_fixtures']})
assert len(dev['development_fixtures'])==40
assert not (base/'mac14b-access-voluntary-complete-v1-20261202').exists()
assert not (base/'mac14b-voluntary-complete-v1').exists()
cloud='origin/codex/cloud-qualification'
prefix='project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02'
cloudfiles=git('ls-tree','--name-only','-r',cloud,'--',prefix).decode().splitlines()
cloud_amend=git('show',cloud+':'+prefix+'/AMENDMENT.md')
assert digest(cloud_amend)==committed(new/'AMENDMENT.md','48dc702')
print(json.dumps(dict(sealed=archive,protected_files=len(protected),measurement_sha256=measurement_sha,
    measurement={k:measurement[k] for k in ('exact_target_attempts','present_deliveries','absent_unavailable','exact_correct_finals','actual_requests')},
    failure_counts={k:reviews[k]['counts'] for k in ['mechanisms-acceptance','contract-mechanisms-acceptance']},
    family_schedule_hashes=schedule_sha,suffix_canonical_hash=canonical(suffix),families=dict(Counter(r['family'] for r in families)),
    family_prefix_case=families[0]['id'],ordinary_unique=identity(families),notice_unique=identity(notices),
    overlap=['zero case IDs','zero frozen task content hashes','zero ordinary source digests'],
    notice_mechanisms=dict(Counter(r['mechanism'] for r in notices)),development_overlap=0,
    observed_local_cloud_ref=git('rev-parse',cloud).decode().strip(),cloud_amendment_sha256=digest(cloud_amend),
    cloud_files=[Path(p).name for p in cloudfiles]),indent=2))
