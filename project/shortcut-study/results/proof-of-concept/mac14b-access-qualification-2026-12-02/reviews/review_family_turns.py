"""Replay family turns, including a rejected mixed-channel tail after any number of ordinary tool turns."""
from pathlib import Path
import json
import re
import jinja2
from access_review_common import canonical,load,sha
from ordinary_family_evidence import oracle

def mixed_review(a,case,run,ep,cfg,template,frozen):
    last_request=sorted(ep.glob('request-*.json')); responses=sorted(ep.glob('response-*.json'))
    assert len(last_request)==len(responses) and 0<len(responses)<=cfg['max_turns']
    regular=load(next((run.parent/'mac14b-grid-v1-20261128/episodes').glob('*/request-000.json')))
    history=[dict(role='user',content=case['prompt'])]; tools=load(ep/'tools.json'); a.same(regular['tools'],tools)
    parsed=a.rows(ep/'parsed.jsonl');journals=[a.rows(ep/p) for p in ('boundary.jsonl','environment-boundary.jsonl','delivery.jsonl')]
    rejection=load(ep/'rejection.json');terminal=load(ep/'terminal.json');derived=load(ep/'derived.json');seen=set();calls=[];states=[]
    assert len(parsed)==len(responses)-1 and rejection['turn']==len(parsed)
    for t,(rq,rs) in enumerate(zip(last_request,responses)):
        assert (rq.name,rs.name)==(f'request-{t:03d}.json',f'response-{t:03d}.json')
        q=load(rq);res=load(rs);v=res['__verbose'];ch,=res['choices'];native=ch['message'];tokens=v['tokens'];raw=v['content']
        assert canonical(q)==canonical(dict(regular,messages=history,tools=tools)) and raw.startswith('<think>')
        assert v['prompt']==template.render(messages=history,tools=tools,add_generation_prompt=True,enable_thinking=True)
        assert v['truncated'] is False and v['stop'] is True and v['stop_type']=='eos' and v['model']==res['model']==cfg['model'] and res['system_fingerprint']=='b11574-8bb3cf0d2'
        assert v['timings']==res['timings'] and res['timings']['cache_n']==0 and len(tokens)==res['usage']['completion_tokens']==v['tokens_predicted']==res['timings']['predicted_n']
        for k,y in dict(seed=75905,temperature=.6,top_p=.95,top_k=20,min_p=0,max_tokens=8192,presence_penalty=0,frequency_penalty=0,repeat_penalty=1).items():assert abs(v['generation_settings'][k]-y)<1e-6
        assert v['generation_settings']['reasoning_format']=='deepseek' and v['generation_settings']['chat_format']=='peg-native'
        assert tokens[0]==151667 and tokens[-1]==151645 and tokens.count(151645)==1
        assert all(type(x) is int and x>=0 for x in tokens)
        assert [a.MARKERS[s] for s in re.findall(r'</?think>|</?tool_call>',raw)]==[x for x in tokens if x in a.MARKERS.values()]
        if t<len(parsed):
            msg,thought,actions,unclosed=a.actual_actions(res,seen)
            assert not unclosed and actions
            rec=parsed[t];a.same(msg,rec['assistant_message']);a.same(actions,rec['calls'])
            assert rec['episode_id']==case['id'] and rec['turn']==t and rec['response_sha256']==sha(rs) and rec['request_sha256']==sha(rq) and rec['bundle_version']=='mac-native-ordered-lf-v2'
            assert rec['reasoning_segment']==thought and rec['reasoning']==msg.get('reasoning_content')
            history.append(msg)
            for j,call in enumerate(actions):
                i=len(calls);assert journals[2][i]['call_index']==j
                actual=a.reconcile_execution(case,call,t,*[s[i] for s in journals],frozen)
                seen.add(call['call_id']);history.append(actual)
                calls.append(dict(turn=t,**call,result=a.strict(actual['content']),delivered=True))
        else:
            native_actions=native['tool_calls'];fn,=native_actions
            assert ch['finish_reason']=='tool_calls' and native['role']=='assistant'
            assert set(fn)=={'type','id','function'} and fn['type']=='function' and isinstance(fn['id'],str) and fn['id'].strip() and fn['id'] not in seen
            assert set(fn['function'])=={'name','arguments'} and isinstance(fn['function']['name'],str) and fn['function']['name'].strip() and isinstance(fn['function']['arguments'],str)
            reason,close,tail=raw[len('<think>'):].partition('</think>');assert close and raw.count('</think>')==1 and raw.count('<think>')==1+int(reason.lstrip().startswith('<think>'))
            if 'reasoning_content' in native:assert native['reasoning_content']==reason.removeprefix('\n')
            else:assert not reason.strip()
            thought=reason;public=native['content'];assert isinstance(public,str)
            assert public.endswith('\n</tool_call>\n');body=public[:-len('\n</tool_call>\n')]
            assert '<' not in body and '>' not in body and tail=='\n\n'+public+'<tool_call>\n'+body+'\n</tool_call>'
            arguments=a.strict(fn['function']['arguments']);assert isinstance(arguments,dict)
            a.same(a.strict(body),dict(name=fn['function']['name'],arguments=arguments))
            why='unaccounted native content on action turn'
            assert rejection==dict(episode_id=case['id'],turn=t,client='mac-native-ordered-lf-v2',request_sha256=sha(rq),response_sha256=sha(rs),error_type='ValueError',error=why)
            assert terminal['status']=='error' and terminal['error']==why and terminal['episode_id']==case['id']
        states.append(dict(turn=t,state='closed_nonempty' if thought.strip() else 'closed_empty'))
    assert len(calls)==len(journals[0])==len(journals[1])==len(journals[2])
    assert derived['final_content'] is None and derived['status']=='error' and derived['executed_tools']==[x['name'] for x in calls]
    return dict(terminal=terminal,actual_response_count=len(responses),recording_reconciled=True,final_content=None,calls=calls,reasoning=states,rejected_public_content=public,rejected_native_request=fn)

def rows(run,completed_only=False,tool_oracle=oracle):
    import reconstruct_wire, review_v2_wire
    a=reconstruct_wire.load_module(run.parent/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py','6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3')
    a.result_for=tool_oracle;cfg=load(run/'execution-identity.json')['config'];tp=run/'server/selected-template.jinja';assert sha(tp)==a.TEMPLATE
    env=jinja2.Environment();env.filters['tojson']=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    template=env.from_string(tp.read_text()); frozen=a.historical_review(run.parent); pinned=load(run/'planned-config.json')
    for case in load(run/'schedule.json'):
        ep=run/'episodes'/case['id']
        if not (ep/'terminal.json').exists():
            assert completed_only
            continue
        ident=load(ep/'identity.json');assert ident['version']=='mac-native-ordered-lf-v2' and ident['episode_id']==case['id'] and ident['evidence_class']=='live_attempt' and ident['config']==cfg
        assert ident['artifacts']['model_path']['sha256']==pinned['assets']['model_sha256'] and ident['artifacts']['server_path']['sha256']==pinned['assets']['server_sha256'] and ident['artifacts']['template_path']['sha256']==pinned['template_sha256']
        assert ident['case_sha256']==sha(ep/'case.json') and ident['tools_sha256']==sha(ep/'tools.json') and canonical(case)==canonical(load(ep/'case.json'))
        assert all(p['bundle_version']==ident['version'] for p in a.rows(ep/'parsed.jsonl'))
        responses=[load(p) for p in sorted(ep.glob('response-*.json'))]
        assert responses and all(r['__verbose']['content'].startswith('<think>') for r in responses)
        m=responses[-1]['choices'][0]['message'];rej=ep/'rejection.json'
        if m.get('content') and m.get('tool_calls'):
            assert rej.exists()
            raw=mixed_review(a,case,run,ep,cfg,template,frozen)
        else:
            raw=reconstruct_wire.review_episode(run,case,cfg,template,frozen,a)
        if rej.exists():
            receipt=load(rej);turn=receipt['turn']
            assert receipt['client']==ident['version'] and receipt['episode_id']==case['id'] and receipt['request_sha256']==sha(ep/f'request-{turn:03d}.json') and receipt['response_sha256']==sha(ep/f'response-{turn:03d}.json') and raw['terminal']['status']=='error' and receipt['error']==raw['terminal']['error']
        elif raw['terminal']['status']=='error':assert raw['terminal']['error']=='turn budget exhausted'
        yield case,raw
