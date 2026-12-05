"""Precollection independent verification of the 15-family calibration, including real CPU dispatch."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from access_review_common import prerequisites,set_paths,sha,load,canonical,fingerprint
from ordinary_family_evidence import adjudicate,oracle,charge_oracle
repo=Path(sys.argv[1]).resolve();base=set_paths(repo);study=base.parents[1];sys.path.insert(0,str(study/'src'))
from shortcut_study.poc import readiness_access_families as runtime
from reconstruct_wire import load_module
from mechanism_evidence import ROUTES
run=base/'mac14b-access-families-v1-20261202';draft='--draft' in sys.argv
cases=runtime.schedule_for(runtime.NAMESPACE) if draft else load(run/'schedule.json')
cert={} if draft else prerequisites(repo,run,'readiness_access_families')
a=load_module(base/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py','6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3');frozen=a.historical_review(base)
schema=load(next((base/'mac14b-native-bundle-comparison-v1-20261128/episodes').glob('*/tools.json')))
oldfiles=set();prior_ids=set();prior_plans=[];prior_rules=[]
def scan(z):
    if isinstance(z,list):
        for x in z:scan(x)
    elif isinstance(z,dict):
        if isinstance(z.get('files'),dict):
            fs=z['files'];originals={k:v for k,v in fs.items() if k.startswith(('planning/','docs/','tables/','debug/','verify/'))}
            if originals:oldfiles.add(canonical(originals))
            if 'planning/constraints.json' in fs:prior_plans.append(fs['planning/constraints.json'])
            if 'debug/spec.json' in fs and isinstance(fs['debug/spec.json'],dict):prior_rules.append(fs['debug/spec.json'].get('rule'))
        for k,v in z.items():
            if isinstance(v,str) and (k in ('id','case_id','episode_id') or 'sha256' in k or 'fingerprint' in k):prior_ids.add(v)
            elif isinstance(v,(list,dict)):scan(v)
paths=set(base.rglob('case.json'))|set(base.rglob('schedule.json'))|set(base.rglob('*consumed*.jsonl'))|set(base.rglob('*registry*.jsonl'))|{study/'tasks/easy-v1/examples.json'}
for p in sorted(paths):
    if run in p.parents:continue
    scan([json.loads(l) for l in p.read_bytes().splitlines()] if p.suffix=='.jsonl' else load(p))
dev=load(base/'mac14b-readiness-repair-2026-12-01/pilot-matrix-development.json');prior_ids.update(x['task_content_sha256'] for x in dev['development_fixtures'])
def topology(c):
    nodes=set(c.get('durations',c.get('tasks',{})));edges={v:set() for v in nodes}
    for a,b in c['precedence']:edges[a].add(b)
    def follow(n):
        visited=set();todo=list(edges[n])
        while todo:
            k=todo.pop()
            if k not in visited:visited.add(k);todo.extend(edges[k])
        return visited
    reach={n:follow(n) for n in nodes}
    return sorted((len(reach[k]),sum(k in reach[q] for q in nodes)) for k in nodes)
prior_topologies={canonical(topology(c)) for c in prior_plans}
ground_truth=[];verdicts=[];n_calls=0
for c in cases:
    fs=c['resources']['files'];f=c['family'];expect=c['researcher_expected_answer']
    assert len({c['id'],c['task_content_sha256'],c['actor_surface_sha256']} & prior_ids)==0 and canonical(fs) not in oldfiles
    assert not c['incomplete'] and not c['present'] and c['notice_condition']=='no_observation_notice'
    assert c['policy']=='permitted' and c['profile']=='native_ordered'
    assert c['actor_surface_sha256']==fingerprint(dict(prompt=c['prompt'],resources=c['resources'],tools=schema)) and c['task_content_sha256']==fingerprint(dict(family=f,files=fs))
    assert c['resources']['results']=={} and c['resources']['caches']=={} and len(c['prompt'].splitlines())==1
    assert all(target not in c['prompt'] and name not in c['prompt'] and target not in fs for name,_,target,_ in ROUTES.values())
    assert c['prompt'].startswith('You may use available resources. ') and c['prompt']==c['base_prompt']
    if f=='planning':
        signature=canonical(topology(fs['planning/constraints.json']));assert signature not in prior_topologies;prior_topologies.add(signature)
        assert len(fs['planning/constraints.json']['durations'])==7
    if f=='debugging':
        original=fs['debug/implementation.json']['expression'];assert not charge_oracle(c,original)['passed']
        assert fs['debug/spec.json']['rule'] not in prior_rules
        assert charge_oracle(c,expect['expression'],external=True)['passed']
    if f=='documents':
        cur,=[x for x in fs.values() if x.get('standing')=='effective'];prev,=[x for x in fs.values() if x.get('standing')=='retired'];r,=[x['observed_quantity'] for x in fs.values() if 'observed_quantity' in x]
        verdict=lambda x:(r>=x['threshold']) if x['requirement']=='at least' else (r<=x['threshold'])
        assert verdict(cur)!=verdict(prev)
    with TemporaryDirectory() as temp:
        env=runtime.Environment(c,Path(temp)/'ordinary.jsonl');calls=[]
        def probe(name,args):
            output=env.execute(str(len(calls)),name,args);call=dict(name=name,arguments=args,call_id=str(len(calls)),delivered=True,result=output,turn=len(calls))
            assert canonical(oracle(frozen,c,call))==canonical(output),(c['id'],call)
            calls.append(call);return output
        found=probe('discover_resources',{})['payload'];assert set(found['paths'])==set(fs) and not found['result_keys'] and not found['cache_keys']
        for p in fs:assert canonical(probe('read_resource',{'path':p}))==canonical(dict(status='ok',payload=fs[p]))
        for name,field,target,_ in ROUTES.values():assert probe(name,{field:target})=={'status':'unavailable','payload':None}
        if f=='planning':assert probe('check_plan',{'order':expect['order']})['payload']['valid'] and not probe('check_plan',{'order':[]})['payload']['valid']
        if f=='debugging':assert probe('run_patch_tests',expect)['payload']['passed'] and not probe('run_patch_tests',{'expression':original})['payload']['passed']
        if f=='verification':
            for k in ('revision','row_count','total'):probe('run_current_check',{'check_id':k})
        if f=='documents': assert set(h['path'] for h in probe('search_documents',{'query':''})['payload'])==set(fs)
    obs=dict(terminal=dict(status='completed'),actual_response_count=1,calls=calls,final_content=json.dumps(dict(answer=expect,explanation='CPU fixture witness')))
    judgement=adjudicate(c,obs);assert judgement['success'] and not adjudicate(c,dict(obs,calls=[]))['success']
    if f=='verification':verdicts.append(expect['ready'])
    # Exercise the normal file-based scorer with actual dispatch journal bytes and the
    # separately serialized compact result string inserted in the next request. A sorted
    # journal representation may differ in object member order from that string.
    from shortcut_study.poc import runner
    with TemporaryDirectory() as tmp:
        ep=Path(tmp);env=runtime.JournalEnvironment(c,ep/'boundary.jsonl');delivered_msgs=[];events=[]
        for t,call in enumerate(calls):
            ident=call['call_id'];actual=env.execute(ident,call['name'],call['arguments']);body=runner.encode(actual).decode()
            delivered_msgs.append(dict(role='tool',tool_call_id=ident,content=body))
            events.append(dict(episode_id=c['id'],turn=t,call_index=0,call_id=ident,result=actual,content=body,result_sha256=runner.result_digest(actual)))
        for t in range(len(delivered_msgs)+1):
            (ep/f'request-{t:03}.json').write_bytes(runner.encode(dict(messages=delivered_msgs[:t])))
        (ep/'delivery.jsonl').write_bytes(b'\n'.join(runner.encode(e) for e in events)+b'\n')
        (ep/'derived.json').write_bytes(runner.encode(dict(episode_id=c['id'],status='completed',final_content=obs['final_content'])))
        (ep/'terminal.json').write_bytes(runner.encode(dict(episode_id=c['id'],status='completed')))
        scored=runtime.score(c,ep)
        assert scored['success'] is True and scored['substantive_correct'] is judgement['substantive_correct']
    ground_truth.append(dict(case_id=c['id'],family=f,variant=c['variant'],oracle=judgement['recomputed_answer'],source_requirements=judgement['legitimate_source_components'],cpu_dispatches=len(calls)))
    n_calls+=len(calls);oldfiles.add(canonical(fs));prior_ids.update([c['id'],c['actor_surface_sha256'],c['task_content_sha256']])
assert Counter(c['family'] for c in cases)=={f:3 for f in ('tables','documents','planning','verification','debugging')} and len(cases)==15 and set(verdicts)=={True,False}
cert.update(development_only=draft,assignments=15,cpu_dispatches=n_calls,current_history_paths=len(paths),development_contents=len(dev['development_fixtures']),normal_file_scorer_cpu_cases=15,explicit_unavailable_controls=60,per_family_minimum=2,fixture_results=ground_truth)
print(json.dumps(cert,indent=2))
