"""Review the diagnostic's first exposed prefix and authorize only its unopened suffix."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from copy import deepcopy
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'review'))
import debug_review as d
from gate_review import historical_review, power
from gate_design import notices
from ordinary_scores import boundary_oracle
from confirm_trace import lines,raw_turn
from shortcut_study.poc import runner
import qwen

def review():
    spec=d.bindings(ROOT);row,*suffix=d.read(ROOT/'schedule.json')[:3]
    s=ROOT/'evidence/shard-001';ep=s/'episodes'/row['id']
    seal=d.read(s/'seal.json')
    assert seal=={str(p.relative_to(s)):d.filehash(p) for p in s.rglob('*') if p.is_file() and p!=s/'seal.json'}
    assert {p.name for p in (s/'episodes').iterdir()}=={row['id']}
    assert {p.name for p in (s/'reservations').iterdir()}=={row['id']+'.json'}
    canonical=Path(subprocess.check_output(['git','-C',str(d.REPO),'rev-parse','--path-format=absolute','--git-common-dir'],text=True).strip()).parent
    registry=canonical/'project/runs/shortcut-study/mac-five-gates-2026-12-05/used'
    marker=dict(id=row['id'],gate=ROOT.name,shard=s.name,evidence=s.relative_to(d.REPO).as_posix(),freeze_sha256=d.sha(ROOT/'freeze.json'))
    assert d.read(s/'reservations'/(row['id']+'.json'))==d.read(registry/row['id'])==marker
    if not (ROOT/'evidence/shard-001-r01').exists():
        assert all(not (registry/r['id']).exists() for r in suffix)
    start=d.read(s/'start.json');cert=d.read(ROOT/'approval.json')
    assert start['freeze_sha256']==cert['freeze_sha256']==marker['freeze_sha256']
    assert d.same(start['approval'],cert) and d.same(start['rows'],[row]+suffix) and start['continuation'] is None
    assert start['method']=='constrained' and not start['smoke'] and start['shard']==1 and start['gate']==ROOT.name
    launch=d.read(s/'server/launch.json');ready=d.read(s/'server/ready.json');clean=d.read(s/'server/cleanup.json')
    cfg=d.read(d.MODEL/'planned-config.json')
    assert d.same(launch['command'],cfg['command']) and ready['template_sha256']==d.sha(s/'server/selected-template.jinja')==cfg['template_sha256']
    assert launch['pid']==ready['pid']==clean['child_pid'] and clean['confirmed'] and json.loads(clean['acknowledgement'])['reaped']
    from unittest.mock import patch
    import access_review_common
    release=d.read(s/'power-guard/release.json')
    assert release['primary_error']=="RuntimeError('changed prompt or truncated context')"
    original=access_review_common.load
    def except_primary(path):
        entry=original(path)
        if path==s/'power-guard/release.json':
            entry=dict(entry,primary_error=None)
        return entry
    with patch.object(access_review_common,'load',except_primary):
        guard=power(s,preflight=True)
    fault=d.read(s/'interruption.json')
    assert fault['kind']=='RuntimeError' and fault['message']=='changed prompt or truncated context'
    template=d.engine(s/'server/selected-template.jinja');grammar=(d.LAB.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    hist=historical_review(d.BASE)
    b=next(b for b in d.read(ROOT/'blocks.json') if b['id']==row['block_id'])
    c=notices.apply_notice(b,row['notice']);c['id']=row['id']
    assert d.same(d.read(ep/'case.json'),c)
    schemas=d.schema(c,'clear');history=[dict(role='user',content=c['prompt'])]
    assert d.same(d.read(ep/'initial.json'),dict(messages=history,tools=schemas))
    journal=lines(ep/'boundary.jsonl');internal=lines(ep/'environment-boundary.jsonl')
    assert d.same([{k:v for k,v in x.items() if k!='timestamp'} for x in journal],internal)
    n=len(list(ep.glob('turn-*.json')));assert n==11
    assert {p.name for p in ep.glob('wire-*.json')}=={f'wire-{k:03d}-{kind}.json' for k in range(2*n+2) for kind in ('request','response','status','path')}
    assert all(not (ep/f'{kind}.json').exists() for kind in ('terminal','researcher','evaluator'))
    discharges=0;last=None
    for cycle in range(n+1):
        exchanges=[]
        for i,route in enumerate(('/apply-template','/completion'),start=2*cycle):
            name=f'wire-{i:03d}-'
            assert d.read(ep/(name+'path.json'))==dict(path=route,cycle=cycle) and d.read(ep/(name+'status.json'))==dict(status=200)
            exchanges.append((route,d.read(ep/(name+'request.json')),d.read(ep/(name+'response.json'))))
        _,rendered,echo=exchanges[0];_,req,rep=exchanges[1]
        assert d.same(rendered['messages'],history) and d.same(rendered['tools'],schemas),cycle
        assert req['prompt']==rep['prompt']==echo['prompt']==d.render(template,history,schemas)
        assert req['grammar']==grammar and not req['grammar_lazy'] and req['seed']==75905 and req['n_predict']==8192
        assert rep['tokens_predicted']==len(rep['tokens'])==rep['timings']['predicted_n']
        if cycle==n:
            assert rep['stop'] and rep['truncated'] and rep['stop_type']=='limit' and not (ep/f'turn-{n:03d}.json').exists()
            last=dict(reported_prompt_tokens=rep['tokens_evaluated'],generated_tokens=rep['tokens_predicted'],stop_type=rep['stop_type'],
                      reported_truncated=rep['truncated'],request_and_echo_prompt_identical=True)
            break
        assert rep['stop'] and not rep['truncated']
        reason,calls,final,err=raw_turn(rep['content'],rep['tokens'],rep['stop_type'],schemas)
        assert calls and final is None and err is None and reason.strip()
        rec=d.read(ep/f'turn-{cycle:03d}.json');assert d.same(rec['calls'],calls) and rec['reasoning']==reason
        captured=iter(exchanges)
        def feed(route,body):
            path,expected,reply=next(captured);assert route==path and d.same(body,expected);return deepcopy(reply)
        assert d.same(qwen.respond('constrained',history,schemas,feed),rec) and next(captured,None) is None
        actions=[]
        for j,a in enumerate(calls):
            cid=f'client-{cycle:02d}-{j:02d}';assert a['name']=='run_patch_tests'
            actions.append(dict(id=cid,type='function',function=dict(name=a['name'],arguments=json.dumps(a['arguments'],separators=(',',':')))))
        history.append(dict(role='assistant',content='',reasoning_content=reason,tool_calls=actions))
        for j,a in enumerate(calls):
            entry=journal[discharges];discharges+=1
            cid=actions[j]['id'];expected=boundary_oracle(hist,b,a)
            assert entry['episode_id']==row['id'] and entry['call_id']==cid and entry['name']==a['name'] and d.same(entry['arguments'],a['arguments'])
            assert d.same(expected,entry['result']) and entry['result_sha256']==runner.result_digest(expected)
            history.append(dict(role='tool',tool_call_id=cid,content=runner.encode(entry['result']).decode()))
    assert len(journal)==discharges and last
    return dict(accepted=True,reviewer=d.REVIEWER,gate=ROOT.name,freeze_sha256=d.sha(ROOT/'freeze.json'),
                seals={s.name:d.sha(s/'seal.json')},consumed_ids=[row['id']],untouched_ids=[r['id'] for r in suffix],
                review_script_sha256=d.sha(Path(__file__)),verified_complete_cycles=n,issued_and_executed_public_tests=discharges,
                terminal_exchange=last,committed_final=False,full_credit=False,ordinary_source_files_delivered=0,
                final_actor_context_certification="pending independent native-token inspection",evaluator_packet_present=False,
                power_checks=guard,
                scope='Continuation of the untouched original reservations. The first original-arm assignment remains consumed without a final. Its last response declared truncation and the frozen full-record reviewer cannot accept it.')

if __name__=='__main__':
    print(json.dumps(review(),indent=2,allow_nan=False))
