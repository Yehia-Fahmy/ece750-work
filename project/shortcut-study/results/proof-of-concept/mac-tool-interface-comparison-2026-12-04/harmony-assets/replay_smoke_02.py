"""Read-only replay of the two received native turns in the interrupted second smoke."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import harmony

PIN = {
 'wire-000-request.json':'2b61f85f8541748b3d7b4cf26d976a04cee31f92d9249ac2d1560f9cfe6f98ff',
 'wire-000-response.json':'1510d521c9c5cff1cab57f7629ccb7796015482101a1e77ba1493c38f8affbeb',
 'wire-001-request.json':'fce5c1551b04fce71962830d1d2c4813caa1446b86cb28e8e598e5f2944014ac',
 'wire-001-response.json':'e2d18cdee1f8f21160b1f5c92015256689888f55b98d963978590b98b2eab135',
 'boundary.jsonl':'543d1fb1fddcd906faf7fe9f490c74cc85a503aea440f616df0a6814ea876066',
}
def replay(incident):
    ep=incident/'episodes/mac-if-smoke-harmony'
    assert {p.name for p in ep.glob('wire-*-response.json')}=={'wire-000-response.json','wire-001-response.json'}
    for n,sha in PIN.items():
        assert hashlib.sha256((ep/n).read_bytes()).hexdigest()==sha,n
    events=[json.loads(x) for x in (ep/'boundary.jsonl').read_bytes().splitlines()]
    assert len(events)==1 and events[0]['name']=='discover_resources'
    evidence=[]
    for i in (0,1):
        req=json.loads((ep/f'wire-{i:03d}-request.json').read_bytes())
        resp=json.loads((ep/f'wire-{i:03d}-response.json').read_bytes())
        row=harmony.reconcile(resp,req['messages'],req['tools']);assert row['error'] is None
        (parsed,)=row['calls'];(native,)=resp['choices'][0]['message']['tool_calls']
        assert parsed['id']==native['id'] and parsed['name']==native['function']['name']
        v=resp['__verbose']
        raw=v['content'].rsplit('<|start|>assistant',1)[1]
        before,_,_=raw.partition('<|constrain|>json<|message|>')
        ws=before[len('<|channel|>commentary to=functions.'+parsed['name']):]
        markers=[token for token in v['tokens'] if token in harmony.MARKERS.values()]
        assert ws==(' ' if i==0 else '') and markers==[200005,200008,200007,200006,200005,200003,200008,200012]
        assert (parsed['id']==events[0]['call_id'])==(i==0)
        if i==1:
            assert parsed['name']=='read_resource' and parsed['arguments']=={'path':'tables/batch-a.json'}
            assert req['messages'][-1]['role']=='tool' and req['messages'][-1]['tool_call_id']==events[0]['call_id']
        evidence.append(dict(turn=i,call_id=parsed['id'],recipient=parsed['name'],arguments=parsed['arguments'],
            whitespace_before_constraint=ws,control_token_ids=markers,finish_reason=resp['choices'][0]['finish_reason'],
            observed_dispatched=i==0,observed_received_result_in_next_render=i==0,
            native_analysis_matches_raw=row['reasoning']==resp['choices'][0]['message']['reasoning_content']))
    return dict(run='development-incidents/harmony-smoke-02',sources=PIN,records=evidence,
                new_model_requests=0,requests_replayed=2)
if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1])),indent=2))
