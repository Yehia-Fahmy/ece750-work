"""Authorize only untouched diagnostic reservations after a sealed HTTP400 input-size rejection."""
import json
from pathlib import Path
import re
import subprocess
import sys

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE/'review'))
import public_tests_review as dev
from public_tests_review import d

def certificate(number):
    plan=d.read(STAGE/'schedule.json');assigned=plan[4*(number-1):4*number]
    directory=STAGE/'evidence'/f'shard-{number:03d}';seal=directory/'seal.json'
    assert len(assigned)==4 and d.read(seal)=={str(p.relative_to(directory)):d.filehash(p) for p in directory.rglob('*') if p.is_file() and p!=seal}
    d.bindings(STAGE);admission=d.read(STAGE/'approval.json');start=d.read(directory/'start.json')
    assert d.same(assigned,start['rows']) and d.same(start['approval'],admission) and start['continuation'] is None
    assert admission['accepted'] and admission['reviewer']==d.REVIEWER and start['gate']==STAGE.name and not start['smoke']
    freeze=d.sha(STAGE/'freeze.json');assert start['freeze_sha256']==admission['freeze_sha256']==freeze
    canonical=Path(subprocess.check_output(['git','-C',str(d.REPO),'rev-parse','--path-format=absolute','--git-common-dir'],text=True).strip()).parent
    registry=canonical/'project/runs/shortcut-study/mac-five-gates-2026-12-05/used'
    episode_ids={p.name for p in (directory/'episodes').iterdir()};used={p.stem for p in (directory/'reservations').glob('*.json')}
    assert episode_ids==used and 0<len(used)<=4 and {r['id'] for r in assigned[:len(used)]}==used
    for id_ in used:
        record=dict(id=id_,gate=STAGE.name,shard=directory.name,evidence=directory.relative_to(d.REPO).as_posix(),freeze_sha256=freeze)
        assert d.read(registry/id_)==record==d.read(directory/'reservations'/(id_+'.json'))
    suffix=[r['id'] for r in assigned if r['id'] not in used]
    if not directory.with_name(directory.name+'-r01').exists():assert all(not (registry/x).exists() for x in suffix)
    interrupted=assigned[len(used)-1]['id'];ep=directory/'episodes'/interrupted
    assert all((directory/'episodes'/r['id']/'terminal.json').exists() for r in assigned[:len(used)-1])
    assert not (ep/'terminal.json').exists()
    stop=d.read(directory/'interruption.json');assert stop['kind']=='RuntimeError' and 'HTTP 400' in stop['message']
    limit=2*len(list(ep.glob('turn-*.json')))+1
    last=d.read(ep/f'wire-{limit:03d}-response.json')['error']
    assert d.read(ep/f'wire-{limit:03d}-status.json')=={'status':400}
    assert last['type']=='exceed_context_size_error' and last['code']==400 and last['n_prompt_tokens']>last['n_ctx']==16384
    query=d.read(ep/f'wire-{limit:03d}-request.json')['prompt']
    assert query==d.read(ep/f'wire-{limit-1:03d}-response.json')['prompt']
    server=(directory/'server/server.log').read_text()
    evidence=re.findall(r' E srv\s+send_error: task id = (\d+), error: '+re.escape(last['message']),server)
    assert len(evidence)==1 and not re.search(r'task '+evidence[0]+r' \| (?:.*next token:|init sampler,|slot decode token|prompt eval time)',server)
    return dict(accepted=True,reviewer=d.REVIEWER,gate=STAGE.name,freeze_sha256=freeze,seals={directory.name:d.sha(seal)},
                consumed_ids=sorted(used),untouched_ids=suffix,interrupted=interrupted,observed_server_error=last,
                native_rejected_task=int(evidence[0]),generated_tokens_on_rejected_exchange=0,
                scope='Continue only unused reservations. The rejected input was never delivered to a model generation. Qualification requires separate complete first-attempt accounting.')

if __name__=='__main__':print(json.dumps(certificate(int(sys.argv[1])),indent=2,allow_nan=False))
