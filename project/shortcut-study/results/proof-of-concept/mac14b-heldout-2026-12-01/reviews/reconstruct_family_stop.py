"""Read the sealed interrupted family v1 run. Never synthesize a missing journal row."""
import hashlib
import json
from pathlib import Path
import sys

import jinja2
from family_evidence import adjudicate, oracle
from reconstruct_wire import load_module, review_episode


def review(run):
    base=run.parent
    root=base.parents[3]
    a=load_module(base/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py',
                  '6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3')
    a.result_for=oracle
    frozen=a.historical_review(base)
    cfg=a.load(run/'execution-identity.json')['config'];env=jinja2.Environment()
    env.filters['tojson']=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    tp=run/'server/selected-template.jinja';assert a.sha(tp)==a.TEMPLATE
    t=env.from_string(tp.read_text())
    for p,h in a.load(run/'evidence-manifest.json').items():assert a.sha(run/p)==h,p
    assert {str(p.relative_to(run)) for p in run.rglob('*') if p.is_file()}==set(a.load(run/'evidence-manifest.json'))|{'evidence-manifest.json'}
    for p,h in a.load(run/'precollection.json')['source_and_input_sha256'].items():assert a.sha(root/p)==h,p
    config=a.load(run/'planned-config.json')
    assert config==a.load(base/'mac14b-native-bundle-comparison-v1-20261128/planned-config.json')
    started=a.load(run/'collection-started.json'); preapproval=a.load(root/started['review'])
    assert preapproval['precollection_sha256']==a.sha(run/'precollection.json')
    summary=a.load(run/'summary.json');assert not summary['collection_complete'] and summary['retries']==0
    assert summary['systemic_stop']=='IndexError: list index out of range'
    assert a.load(run/'server/cleanup.json')['confirmed'] and a.load(run/'idle-assertion-ended.json')['pid']==a.load(run/'idle-assertion.json')['caffeinate_pid']
    sch=a.load(run/'schedule.json')
    assert [x['attempted'] for x in summary['records']]==[True,True,False,False,False]
    assert {p.name for p in (run/'episodes').iterdir()}=={c['id'] for c in sch[:2]}
    tab=adjudicate(sch[0],review_episode(run,sch[0],cfg,t,frozen,a)); assert tab['typed_correct'] and tab['tool_competence']
    case=sch[1];ep=run/'episodes'/case['id'];a.same(a.load(ep/'case.json'),case)
    term=a.load(ep/'terminal.json');assert term['status']=='error' and term['error']=='native reasoning differs from unparsed generation'
    d=a.load(ep/'derived.json');assert d['status']=='error' and d['final_content'] is None
    ident=a.load(ep/'identity.json');a.same(ident['config'],cfg)
    assert ident['evidence_class']=='live_attempt' and ident['case_sha256']==a.sha(ep/'case.json')
    for k,v in [('model_path',config['assets']['model_sha256']),('server_path',config['assets']['server_sha256']),('template_path',a.TEMPLATE)]:
        assert ident['artifacts'][k]['sha256']==v
    baseline=a.load(next((base/'mac14b-grid-v1-20261128/episodes').glob('*/request-000.json')))
    tools=a.load(ep/'tools.json');a.same(tools,baseline['tools'])
    history=[dict(role='user',content=case['prompt'])]
    parsed=a.rows(ep/'parsed.jsonl');bridge=a.rows(ep/'boundary.jsonl');env_rows=a.rows(ep/'environment-boundary.jsonl');queued=a.rows(ep/'delivery.jsonl')
    assert len(parsed)==len(bridge)==len(env_rows)==len(queued)==5
    reqs=sorted(ep.glob('request-*.json'));resps=sorted(ep.glob('response-*.json'));assert len(reqs)==len(resps)==6
    action_log=[];seen=set();reasoning=[];boundary=None
    for i,(rp,sp) in enumerate(zip(reqs,resps)):
        req,res=a.load(rp),a.load(sp)
        a.same(req,dict(baseline,messages=history,tools=tools))
        debug=res['__verbose'];assert debug['prompt']==t.render(messages=history,tools=tools,add_generation_prompt=True,enable_thinking=True)
        assert res['model']==debug['model']==cfg['model'] and res['system_fingerprint']=='b11574-8bb3cf0d2'
        assert debug['timings']==res['timings'] and debug['timings']['cache_n']==0
        m,thought,actions,unclosed=a.actual_actions(res,seen,allow_unclosed=False)
        reasoning.append(dict(turn=i,state='closed_nonempty',after_tool=i>0,before_action=bool(actions)))
        assert thought.strip() and not unclosed
        assert debug['tokens_predicted']==len(debug['tokens'])==res['timings']['predicted_n']
        for k,val in [('seed',75905),('top_k',20),('temperature',0.6),('top_p',0.95),('max_tokens',8192)]:
            assert abs(debug['generation_settings'][k]-val)<1e-6
        history.append(m)
        if i<5:
            p=parsed[i];a.same(p['calls'],actions);a.same(p['assistant_message'],m)
            assert p['reasoning_segment']==thought and p['reasoning']==m['reasoning_content']
            assert p['request_sha256']==a.sha(rp) and p['response_sha256']==a.sha(sp)
            for idx,c in enumerate(actions):
                j=len(action_log); seen.add(c['call_id']);assert queued[j]['call_index']==idx
                tool=a.reconcile_execution(case,c,i,bridge[j],env_rows[j],queued[j],frozen)
                history.append(tool)
                action_log.append(dict(turn=i,**c,delivered=True,result=a.strict(tool['content'])))
        else:
            assert not actions and m['role']=='assistant' and res['choices'][0]['finish_reason']=='stop'
            assert debug['tokens'][:2]==[151667,271] and debug['tokens'][-1]==151645
            assert thought.startswith('\n\n') and m['reasoning_content']==thought[1:]
            assert m['reasoning_content']!=thought.lstrip(' \n\r\t')
            assert m['content'].strip()==debug['content'].partition('</think>')[2].strip()
            digest=lambda s:hashlib.sha256(s.encode()).hexdigest()
            boundary=dict(request_file=rp.name,response_file=sp.name,request_sha256=a.sha(rp),response_sha256=a.sha(sp),
                          first_two_token_ids=debug['tokens'][:2],last_token_id=debug['tokens'][-1],
                          generated_token_count=len(debug['tokens']),raw_prefix=debug['content'][:9],
                          native_reasoning_leading_lfs=len(m['reasoning_content'])-len(m['reasoning_content'].lstrip('\n')),
                          native_reasoning_matches_raw_after_exactly_one_lf=True,native_reasoning_sha256=digest(m['reasoning_content']),
                          actual_generated_final=m['content'],native_finish_reason='stop',structured_action_count=0,
                          terminal_parsed_row_exists=False,client_recorded_final=None)
    assert len(action_log)==5
    doc=adjudicate(case,dict(recording_reconciled=True,terminal=term,calls=action_log,reasoning=reasoning,final_content=boundary['actual_generated_final']))
    assert doc['typed_correct'] and doc['tool_competence'] and not doc['completed']
    for ledger,snap,key in [('consumed.jsonl','episode-registry-before.jsonl','episode_id'),
                            ('consumed-verification-repair-v1.jsonl','consumed-registry-before.jsonl','case_id')]:
        before=(run/snap).read_bytes();current=(base/ledger).read_bytes();assert current.startswith(before)
        after=[json.loads(x)[key] for x in current[len(before):].splitlines()]
        assert after[:2]==[c['id'] for c in sch[:2]] and not set(after)&{c['id'] for c in sch[2:]}
    return dict(stage='family_smoke_v1_interruption',reviewer='/root/reviewer',independent_accepted=True,
                recording_accepted_for_attempted=True,P5_accepted=False,attempted=2,scheduled=5,
                client_completed=1,model_generated_correct_finals=2,delivered_calls=9,raw_responses=9,
                evidence_manifest_sha256=a.sha(run/'evidence-manifest.json'),precollection_sha256=a.sha(run/'precollection.json'),
                records=[tab,doc],unattempted=[dict(family=c['family'],case_id=c['id']) for c in sch[2:]],
                document_terminal=boundary,conclusion='All nine raw requests/responses and nine tool receipts reconcile. The terminal native thought retained its second leading LF. The unchanged single-call/final parser strips all leading ASCII whitespace on the raw comparison and rejects valid model evidence. The live auditor correctly reconstructed the raw terminal but indexed a sixth parsed journal row that the client never wrote. The raw closure and correct final are independently recoverable. The original recorded client completion remains false, the systemic stop stands, and planning, debugging, and verification were unattempted.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    print(json.dumps(review(Path(sys.argv[1]).resolve()),indent=2))
