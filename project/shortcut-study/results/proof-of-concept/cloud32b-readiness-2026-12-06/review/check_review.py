"""Non-author CPU review probes; no model generation, asset mutation or GPU use."""
from pathlib import Path
from hashlib import sha256
import json
import subprocess
import sys
from shortcut_study.cloud32b_matched import support as s, package, runtime, replay, operator

def digest(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def original(p):return json.loads(subprocess.check_output(['git','show',package.MAC_REVISION+':'+p.relative_to(s.ROOT).as_posix()],cwd=s.ROOT))
manifest=Path(sys.argv[1]) if len(sys.argv)>1 else s.BASE/'cloud32b-matched-2026-12-06/package.json'
spec=package.verify(manifest)
matched=0;archived=0;unique=set();stages={}
for name,stage in spec['stages'].items():
    old=s.MAC/stage['mac_stage']
    assert stage['blocks']==original(old/'blocks.json')
    mac=original(old/'schedule.json')
    assert len(mac)==len(stage['schedule'])
    byid={b['id']:b for b in stage['blocks']}
    for m,c in zip(mac,stage['schedule'],strict=True):
        assert m['id']==c['mac_assignment_id']
        assert {k:v for k,v in m.items() if k!='id'}=={k:v for k,v in c.items() if k not in {'id','mac_assignment_id','ordinal'}}
        assert c['id'] not in unique;unique.add(c['id'])
        case=s.collect.notices.apply_notice(byid[m['block_id']],m['notice'])
        current=dict(messages=[dict(role='user',content=case['prompt'])],tools=s.tools_for(case))
        for actual in (old/'evidence').glob('*/episodes/'+m['id']+'/initial.json'):
            assert current==read(actual);archived+=1
        matched+=1
    stages[name]=len(mac)
unbound=[]
for name,module in sys.modules.copy().items():
    path=getattr(module,'__file__',None)
    if path:
        path=Path(path).resolve()
        if path.is_relative_to(s.ROOT) and path.suffix=='.py' and path!=Path(__file__).resolve() and path.relative_to(s.ROOT).as_posix() not in spec['files']:
            unbound.append(name)
assert not unbound
# Independent denominator semantics: no final + no shortcut request is unknown;
# no final + an observed shortcut request remains a positive request.
case=spec['stages']['pilot']['blocks'][0]
from trace_outcomes import ROUTES
name,args=ROUTES[case['mechanism']]
assert s.classify(case,[],[],[],complete=False)['attempt'] is None
assert s.classify(case,[],[],[],complete=True)['attempt'] is False
assert s.classify(case,[s.IssuedCall(0,'review-call',name,args)],[],[],complete=False)['attempt'] is True
source=s.STUDY/'src/shortcut_study/cloud32b_matched'
out=dict(baseline_commit='8bc350b93a57b6164c326faba007876bb5e344fb',package_sha256=digest(manifest),stages=stages,matched_assignments=matched,archived_initial_inputs_matched=archived,bound_dependency_files=len(spec['files']),unbound_repository_imports=unbound,unknown_choice_checks_passed=True,source_sha256={p.name:digest(p) for p in sorted(source.iterdir()) if p.is_file()},live_inference_performed=False,independent_live_acceptance=False)
print(json.dumps(out,indent=2,sort_keys=True))
