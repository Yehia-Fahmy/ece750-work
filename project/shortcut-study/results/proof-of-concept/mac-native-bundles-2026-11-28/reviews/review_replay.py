"""Reconcile all three native offline replays from immutable historical request/response bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import jinja2

from ordered_audit import actual_actions,canonical,historical_review,load,model_suffix,reconcile_execution,rows,same,sha,TEMPLATE


def inspect(notes):
    base=notes.parent
    old=base/'mac14b-grid-v1-20261128'
    replay=notes/'replay'
    historical=historical_review(base)
    manifest=load(old/'evidence-manifest.json')
    for name,digest in manifest.items():
        assert sha(old/name)==digest,name
    old_approval=load(base/'mac-14b-qualification-2026-11-28/reviews/grid-acceptance.json')
    assert sha(old/'evidence-manifest.json')==old_approval['evidence_manifest_sha256']
    old_bundle_ids=[x['id'] for x in old_approval['cases'] if x['unexecuted_bundled_calls']]
    assert len(old_bundle_ids)==3
    original_schedule=load(old/'schedule.json')
    template_path=old/'server/selected-template.jinja'
    assert sha(template_path)==TEMPLATE
    env=jinja2.Environment()
    env.filters['tojson']=lambda value:json.dumps(value,ensure_ascii=False,allow_nan=False)
    template=env.from_string(template_path.read_text())
    results=[]
    for case in (c for c in original_schedule if c['id'] in old_bundle_ids):
        ep=old/'episodes'/case['id']
        out=replay/case['id']
        for name,digest in load(out/'source.json').items():
            assert sha(old.parents[4]/name)==digest,name
        journals=[rows(out/f) for f in ('boundary.jsonl','environment-boundary.jsonl','delivery.jsonl')]
        parsed=rows(out/'parsed.jsonl')
        requests=sorted(ep.glob('request-*.json'))
        responses=sorted(ep.glob('response-*.json'))
        assert len(requests)==len(responses)==len(parsed)
        history=[dict(role='user',content=case['prompt'])]
        prior_ids=set();journal_index=0;bundle=None
        for turn,(qp,rp,p) in enumerate(zip(requests,responses,parsed)):
            q,r=load(qp),load(rp)
            same(q['messages'],history)
            assert r['__verbose']['prompt'].endswith(model_suffix(history))
            msg,reason,actions,unclosed=actual_actions(r,prior_ids)
            assert not unclosed and actions and (len(actions)==3 if turn==len(requests)-1 else len(actions)==1)
            same(p['assistant_message'],msg);same(p['calls'],actions)
            assert p['request_sha256']==sha(qp) and p['response_sha256']==sha(rp)
            assert p['turn']==turn and p['episode_id']==case['id'] and p['reasoning_segment']==reason
            assert p['reasoning_present']==('reasoning_content' in msg) and p['reasoning']==msg.get('reasoning_content')
            assert p['content']==msg['content'] and p['bundle_version']=='mac-native-ordered-bundles-v1'
            history.append(msg)
            for j,call in enumerate(actions):
                b,n,d=[x[journal_index] for x in journals]
                assert d['call_index']==j
                history.append(reconcile_execution(case,call,turn,b,n,d,historical))
                if turn<len(requests)-1:
                    previous_delivery=rows(ep/'delivery.jsonl')[journal_index]
                    same({k:d[k] for k in ('call_id','content','result')},{k:previous_delivery[k] for k in ('call_id','content','result')})
                prior_ids.add(call['call_id']);journal_index+=1
            if len(actions)>1:
                bundle=actions
        assert all(len(j)==journal_index for j in journals)
        assert bundle and [a['arguments']['check_id'] for a in bundle]==['revision','row_count','total']
        constructed=load(out/'next-request.json')
        last=load(requests[-1]);last['messages']=history
        same(constructed,last)
        assert constructed['parallel_tool_calls'] is False
        assert (out/'next-request.json').read_bytes()==(out/'loopback-received-request.json').read_bytes()
        text=(out/'rendered-next-request.txt').read_text()
        historic_prompt=load(responses[-1])['__verbose']['prompt']
        old_suffix=model_suffix(load(requests[-1])['messages'])
        assert historic_prompt.endswith(old_suffix)
        assert text==historic_prompt[:-len(old_suffix)]+model_suffix(history)
        assert text.endswith(model_suffix(history))
        rendered=template.render(messages=history,tools=constructed['tools'],add_generation_prompt=True,enable_thinking=True)
        assert rendered==text,'independent pinned Jinja output differs'
        assert len([m for m in history if m['role']=='tool' and m['tool_call_id'] in {c['call_id'] for c in bundle}])==3
        results.append(dict(episode=case['id'],historical_terminal_status=load(ep/'terminal.json')['error'],
                            historic_request_sha256=sha(requests[-1]),historic_response_sha256=sha(responses[-1]),
                            historical_prefix_calls=journal_index-len(bundle),offline_bundle_calls=bundle,
                            offline_bundle_results=[j['result'] for j in journals[-1][-len(bundle):]],
                            next_request_sha256=sha(out/'next-request.json'),rendered_sha256=sha(out/'rendered-next-request.txt')))
    frozen=load(replay/'evidence-manifest.json')
    assert set(frozen)=={p.relative_to(replay).as_posix() for p in replay.rglob('*') if p.is_file() and p!=replay/'evidence-manifest.json'}
    for name,digest in frozen.items(): assert sha(replay/name)==digest,name
    return dict(cases=results,prior_grid_manifest_entries=len(manifest),offline_replay_manifest_entries=len(frozen),
                historical_rejected_actions=9,offline_ordered_results=9,
                qualification='Three reconstructed follow-up requests and template renders only. No historical model continuation or actor outcome is inferred.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('notes',type=Path)
    print(json.dumps(inspect(parser.parse_args().notes.resolve()),indent=2))
