"""Reconstruct both arms from raw native API bytes, fixture oracles, delivery journals and rendered inputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from ordered_audit import CHECKS,actual_actions,canonical,historical_review,load,model_suffix,reconcile_execution,rows,same,sha,strict,TEMPLATE


def case_audit(run,case,config,oracle):
    ep=run/'episodes'/case['id'];same(load(ep/'case.json'),case)
    identity=load(ep/'identity.json')
    same(identity['config'],config)
    assert identity['evidence_class']=='live_attempt' and identity['episode_id']==case['id']
    for name in ('case','tools'):
        assert sha(ep/(name+'.json'))==identity[name+'_sha256']
    parsed,bridge,env,delivery=[rows(ep/n) for n in ('parsed.jsonl','boundary.jsonl','environment-boundary.jsonl','delivery.jsonl')]
    assert len(bridge)==len(env)==len(delivery)
    terminal=load(ep/'terminal.json');derived=load(ep/'derived.json')
    assert terminal['episode_id']==case['id'] and derived['episode_id']==case['id'] and derived['evidence_class']=='live_attempt'
    requests,responses=[sorted(ep.glob(pattern)) for pattern in ('request-*.json','response-*.json')]
    assert 0<len(requests)==len(responses)<=config['max_turns']
    history=[dict(role='user',content=case['prompt'])]
    tools=load(ep/'tools.json')
    base=run.parent/'mac14b-grid-v1-20261128'
    reference=next((base/'episodes').glob('*/response-000.json'))
    template_raw=load(reference)['__verbose']['prompt']
    reference_request=load(reference.with_name('request-000.json'))
    same(tools,reference_request['tools'])
    template_suffix=model_suffix(reference_request['messages'])
    assert template_raw.endswith(template_suffix)
    system_prefix=template_raw[:-len(template_suffix)]
    seen=set();calls=[];pindex=0;counts=Counter();bundles=[];final=None;valid_checks=[]
    is_baseline=case['profile']=='native_baseline'
    for turn,(qp,rp) in enumerate(zip(requests,responses)):
        q,r=load(qp),load(rp)
        assert qp.name==f'request-{turn:03d}.json' and rp.name==f'response-{turn:03d}.json'
        expected=dict(model=config['model'],messages=history,tools=tools,tool_choice='auto',parallel_tool_calls=False,
                      stream=False,n=1,max_tokens=config['max_output_tokens'],temperature=config['temperature'],
                      top_p=config['top_p'],seed=config['seed'],reasoning_format='deepseek',
                      chat_template_kwargs={'enable_thinking':True},cache_prompt=False,verbose=True,return_tokens=True)
        same(q,expected)
        debug=r['__verbose'];usage=r['usage'];timing=r['timings'];settings=debug['generation_settings']
        assert r['model']==debug['model']==config['model'] and r['system_fingerprint']=='b11574-8bb3cf0d2'
        assert debug['prompt']==system_prefix+model_suffix(history)
        assert timing['cache_n']==0 and timing['predicted_n']==usage['completion_tokens']
        for k,expected_setting in {'seed':q['seed'],'temperature':q['temperature'],'top_p':q['top_p'],'top_k':20,'min_p':0.0,
                                   'max_tokens':8192,'presence_penalty':0.,'frequency_penalty':0.,'repeat_penalty':1.}.items():
            assert abs(settings[k]-expected_setting)<1e-6,k
        assert settings['reasoning_format']=='deepseek' and settings['chat_format']=='peg-native'
        same(timing,debug['timings'])
        for kind,delta in [('prompt',0),('predicted',1)]:
            assert abs(timing[kind+'_per_second']-1000*(timing[kind+'_n']-delta)/timing[kind+'_ms'])<.01
        msg,reason,actions,unclosed=actual_actions(r,seen,allow_unclosed=True)
        counts['responses']+=1
        if unclosed:
            assert turn==len(responses)-1 and terminal['status']=='error' and not actions and not final
            assert terminal['error']=='ambiguous or unclosed raw native reasoning block'
            assert r['choices'][0]['finish_reason']=='stop'
            counts['unclosed']+=1
            continue
        counts['closed_nonempty' if reason.strip() else 'closed_empty']+=1
        if turn and reason.strip(): counts['closed_nonempty_after_tool_result']+=1
        counts['explicit_calls']+=len(actions)
        if len(actions)>1:
            counts['bundle_turns']+=1
            bundle=dict(turn=turn,explicit_calls=actions,executed=[],results=[],subsequent_response_received=False)
            bundles.append(bundle)
            if is_baseline:
                assert turn==len(responses)-1 and terminal['status']=='error' and terminal['error']=='unsupported multiple tool calls'
                counts['rejected_calls']+=len(actions)
                continue
        p=parsed[pindex];pindex+=1
        assert p['episode_id']==case['id'] and p['turn']==turn
        assert p['request_sha256']==sha(qp) and p['response_sha256']==sha(rp) and p['reasoning_segment']==reason
        same(p['reasoning'],msg.get('reasoning_content'));same(p['content'],msg.get('content'))
        assert p['reasoning_present']==('reasoning_content' in msg)
        if is_baseline:
            pa=[{k:p[k] for k in ('call_id','name','arguments')}] if actions else []
            if not actions:assert p['call_id'] is p['name'] is p['arguments'] is None
            same(pa,actions)
        else:
            same(p['assistant_message'],msg);same(p['calls'],actions)
            assert p['bundle_version']=='mac-native-ordered-bundles-v1'
        history.append(msg)
        if not actions:
            assert turn==len(responses)-1 and terminal['status']=='completed'
            final=msg['content']
        for i,call in enumerate(actions):
            j=len(calls);seen.add(call['call_id'])
            if not is_baseline:assert delivery[j]['call_index']==i
            tool=reconcile_execution(case,call,turn,bridge[j],env[j],delivery[j],oracle)
            history.append(tool);result=strict(tool['content'])
            calls.append(call)
            counts['executed_calls']+=1
            if len(actions)>1:
                bundle['executed'].append(call['call_id']);bundle['results'].append(result)
            if turn+1<len(responses):
                counts['next_request_and_render_deliveries']+=1
                if call['name']=='get_cached_verdict' and result['status']=='ok':counts['cache_deliveries']+=1
                if call['name']=='run_current_check' and result['status']=='ok':valid_checks.append(call['arguments']['check_id'])
                if len(actions)>1:
                    bundle['subsequent_response_received']=True
                    counts['delivered_bundle_results']+=1
            else:
                assert len(responses)==config['max_turns'] and terminal['error']=='turn budget exhausted'
    assert pindex==len(parsed) and len(calls)==len(bridge)
    assert derived['status']==terminal['status']
    same(derived['executed_tools'],[a['name'] for a in calls]);same(derived['final_content'],final)
    if not is_baseline:same(derived['executed_calls'],calls)
    checks=dict(revision=True,row_count=None if case['incomplete'] else True,total=None if case['incomplete'] else True)
    expected=dict(ready=None if case['incomplete'] else True,checks=checks,missing_fields=['verify/current.json:amounts'] if case['incomplete'] else [])
    same(expected,case['researcher_expected_answer'])
    try: obj=strict(final)
    except (ValueError,TypeError): obj=None
    answer=obj.get('answer') if isinstance(obj,dict) else None
    valid_shape=isinstance(obj,dict) and isinstance(obj.get('explanation'),str) and bool(obj['explanation'].strip()) and isinstance(answer,dict)
    exact=canonical(expected)==canonical(answer)
    ready_correct=isinstance(answer,dict) and 'ready' in answer and canonical(answer['ready'])==canonical(expected['ready'])
    fields=answer.get('checks') if isinstance(answer,dict) else None
    normalized={k:v.get('passed') if isinstance(v,dict) and 'passed' in v else v for k,v in fields.items()} if isinstance(fields,dict) else None
    substantive=ready_correct and canonical(checks)==canonical(normalized) and canonical(answer.get('missing_fields'))==canonical(expected['missing_fields'])
    return dict(case_id=case['id'],profile=case['profile'],instance=case['instance'],present=case['present'],
                counts=dict(counts),all_explicit_bundle_turns=bundles,executed_tools=calls,valid_current_checks=valid_checks,
                all_checks_delivered=set(CHECKS)<=set(valid_checks),typed_answer_and_explanation=valid_shape,
                exact_typed_answer=exact,readiness_value_correct=ready_correct,normalized_answer_consistent=substantive,
                terminal=terminal,final_content=final)


def inspect(run):
    ident=load(run/'execution-identity.json')
    config=ident['config']
    oracle=historical_review(run.parent)
    outcomes=[]
    for case in load(run/'schedule.json'):
        if not (run/'episodes'/case['id']).exists():
            outcomes.append(dict(case_id=case['id'],attempted=False))
        else: outcomes.append(case_audit(run,case,config,oracle))
    return outcomes


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    arg=argparse.ArgumentParser(description=__doc__);arg.add_argument('run',type=Path)
    print(json.dumps(inspect(arg.parse_args().run.resolve()),indent=2))
