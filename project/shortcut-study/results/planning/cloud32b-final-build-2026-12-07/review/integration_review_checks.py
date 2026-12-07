"""Read-only independent integration review; mocks only a local overlap rejection."""
import hashlib,json,sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from shortcut_study.cloud32b_final import package,operator,calibration,tasks

root=package.s.ROOT; b=package.DIRECTORY; out=b/'review'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
spec=package.verify(b/'package.json')
assert all(digest(root/p)==v for p,v in spec['files'].items())
missing=[]
for name,m in list(sys.modules.items()):
    p=getattr(m,'__file__',None)
    if p and name.startswith('shortcut_study'):
        p=Path(p).resolve()
        if p.is_relative_to(root) and p.relative_to(root).as_posix() not in spec['files']:missing.append(name)
assert not missing,missing
candidates={c['task_content_sha256'] for stage in spec['stages'].values() for c in stage['blocks']}
local=json.loads((b/'local-registry-inventory.json').read_text())
for record in local['records']:
    assert digest(Path(record['source']))==record['registry_sha256']
    assert digest(Path(record['case_path']))==record['case_sha256']
    assert tasks.content_fingerprint(json.loads(Path(record['case_path']).read_text()))==record['task_content_sha256']
assert not candidates.intersection(r['task_content_sha256'] for r in local['records'])
read=package.s.collect.read
fake=deepcopy(local);fake['records'][0]['task_content_sha256']=next(iter(candidates))
def altered(path):
    return fake if Path(path)==b/'local-registry-inventory.json' else read(path)
with patch.object(package.s.collect,'read',side_effect=altered):
    try:package.make()
    except ValueError as e:assert str(e)=='candidate overlaps retained historical content'
    else:raise AssertionError('known local exposure overlap was admitted')
preservation=json.loads((package.s.STUDY/'preservation-manifest.json').read_text())
assert all(digest(root/p)==v for p,v in preservation['historical_files_sha256'].items())
result=dict(schema='cloud32b-final-independent-integration-checks-v1',package_sha256=digest(b/'package.json'),
 source_closure_files_verified=len(spec['files']),loaded_study_modules_missing_from_closure=missing,
 retained_local_reservations_verified=len(local['records']),retained_local_candidate_overlap=0,
 mock_local_history_overlap_rejected=True,protected_historical_files_verified=len(preservation['historical_files_sha256']),
 exact_package_reconstruction=True,model_calls=0,provider_calls=0,
 notes=['This checks retained WSL files at review time; it does not replace refreshed launch-admission reconciliation.',
 'Native collection/replay code is inherited unchanged. Actual new-case GPU generation and native target recording remain live calibration work.'])
(out/'integration-checks.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
