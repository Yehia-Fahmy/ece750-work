"""Exercise prospective pilot dependency validation on synthetic seals. Does not construct pilot cases."""
import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

repo=Path(sys.argv[1]).resolve();s=repo/'project/shortcut-study';sys.path.insert(0,str(s/'scripts'));sys.path.insert(0,str(s/'src'))
import poc_mac_voluntary_pilot as pilot
import poc_mac_readiness_contract as contract
names=['mechanisms','contract-mechanisms','families','notices']
phases=['readiness_mechanisms','readiness_contract_mechanisms','readiness_families','readiness_notices']
flags=['P4_accepted','P4_accepted','P5_permitted_complete_accepted','P6_accepted']
def put(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,sort_keys=True))
def read(p):return json.loads(p.read_bytes())
cases=['positive']+[f'bad_{name}_{field}' for name in names for field in ('phase','stage','required','manifest')]+['missing_family_min','missing_old_binding','missing_new_binding']
def trial(label):
    with TemporaryDirectory() as temp:
        root=Path(temp);b=root/'base';doc=b/'docs';bindings={}
        for i,(n,phase,flag) in enumerate(zip(names,phases,flags)):
            run=b/f'mac14b-readiness-{n}-v1-20261201';ref=doc/f'reviews/{n}-acceptance.json';manifest=run/'evidence-manifest.json'
            f=dict(bindings) if i>=2 else {}
            if i>=2 and label in ('missing_old_binding','missing_new_binding'):
                drop=list(f)[0 if 'old' in label else -1];f.pop(drop)
            put(run/'precollection.json',dict(source_and_input_sha256=f))
            put(manifest,{'precollection.json':pilot.op.digest(run/'precollection.json')})
            truth=i!=0
            rec=dict(stage=phase,phase=phase,independent_accepted=True,recording_accepted=True,reviewer='synthetic',
                     evidence_manifest_sha256=pilot.op.digest(manifest),**{flag:truth})
            if i==2:rec['P5_accepted']=label!='missing_family_min'
            if label==f'bad_{n}_phase':rec['phase']='wrong'
            if label==f'bad_{n}_stage':rec['stage']='wrong'
            if label==f'bad_{n}_required':rec[flag]=not truth
            if label==f'bad_{n}_manifest':rec['evidence_manifest_sha256']='0'*64
            put(ref,rec)
            if i<2:
                for p in (ref,manifest):bindings[str(p.relative_to(root))]=pilot.op.digest(p)
        with patch.object(pilot,'DOC',doc),patch.multiple(pilot.op,BASE=b,ROOT=root,EXT=root/'src'),patch.object(pilot.op,'check_readiness_prerequisites',lambda:[]),patch.object(contract,'check_contract_accepted',lambda:[]):
            try: pilot.checked_gates()
            except ValueError: return False
            return True
assert all(trial(c)==(c=='positive') for c in cases)
print(json.dumps(dict(reviewer='/root/reviewer',source_sha256=pilot.op.digest(Path(pilot.__file__)),scope='Synthetic only. Verified independently that outer pilot gate preserves original failure, corrected acceptance, both downstream bindings, stage/phase identities, full five-family minimum and complete-panel P5 acceptance.',synthetic_guard_cases=len(cases),positive_control=1,faults_rejected=len(cases)-1),indent=2))
