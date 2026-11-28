"""Independently verify the frozen native Mac schedule and build before collection.

Run on the collection Mac with access to the weights and native binary. This
read-only verifier never launches llama.cpp. Review and sign-off are separate.
"""
import argparse
import hashlib
import json
from pathlib import Path

MODEL = '500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0'
TEMPLATE = '57f1fd00f0013a2be96aa79b857391f27e23df5b5f847072b524c897e24d0361'
UPSTREAM = '8bb3cf0d216a5ae48360179f2931daf284be4d01'
CHECKPOINT = '530227a7d994db8eca5ab5ced2fb692b614357fd'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def canon(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canon(value).encode()).hexdigest()


def verify(run):
    root = run.parents[4]
    base = run.parent
    ext = root/'project/shortcut-study'
    reviews = base/'mac-14b-qualification-2026-11-28/reviews'
    prior = base/'interface-comparison-v1-20261128'
    schedule = load(run/'schedule.json')
    pre = load(run/'precollection.json')
    phase = pre['phase']
    assert phase in ('demo','grid') and run.name == f'mac14b-{phase}-v1-20261128'
    assert pre['first_attempt_only'] is True and pre['retries'] == 0
    assert not (run/'collection-started.json').exists() and not (run/'episodes').exists()
    bindings = pre['source_and_input_sha256']
    for name,digest in bindings.items():
        path = (root/name).resolve()
        assert path.is_relative_to(root) and sha(path) == digest, name
    for p in [*list((ext/'src/shortcut_study').rglob('*.py')),ext/'scripts/poc_mac14b.py',
              ext/'scripts/poc_verification_repair.py',ext/'tests/test_poc_mac14b.py',
              reviews.parent/'PLAN.md',reviews.parent/'build-record.json',
              run/'schedule.json',run/'planned-config.json',run/'consumed-registry-before.jsonl']:
        assert str(p.relative_to(root)) in bindings, p
    for name,digest in load(reviews/'operator-cpu-review.json')['source_sha256'].items():
        assert digest==bindings[name]
    plan=load(run/'planned-config.json')
    assert plan['runtime_revision']==UPSTREAM and plan['template_sha256']==TEMPLATE
    expected_config=dict(endpoint='http://127.0.0.1:18086',model='shortcut-qwen3-14b-q4km',max_turns=24,
        max_output_tokens=8192,max_request_bytes=1048576,max_response_bytes=4194304,timeout_seconds=2100.0,
        temperature=0.6,top_p=0.95,seed=75905)
    assert canon(plan['config'])==canon(expected_config)
    assets=plan['assets']
    model,server=Path(assets['model_path']),Path(assets['server_path'])
    assert model.name=='Qwen3-14B-Q4_K_M.gguf' and model.stat().st_size==assets['model_size']==9001752960
    assert assets['checkpoint_revision']==CHECKPOINT and sha(model)==assets['model_sha256']==MODEL
    checked=load(reviews/'build-review.json')
    assert checked['build_record_sha256']==sha(reviews.parent/'build-record.json')
    assert sha(server)==checked['server_sha256']==assets['server_sha256']
    hist=load(base/'poc-demo-v8-14b/execution-identity.json')
    cmd=list(hist['server_command'])
    cmd[0]=str(server)
    for arg,v in [('--model',str(model)),('--n-gpu-layers','999'),('--device','MTL0')]:
        assert cmd.count(arg)==1
        cmd[cmd.index(arg)+1]=v
    assert cmd==plan['command'] and plan['startup_timeout_seconds']==600
    contents=set()
    seen_ids=set()
    ledgers=list(base.glob('consumed*.jsonl'))
    histories=[p for p in base.glob('*/schedule.json') if p.parent!=run]+[ext/'tasks/easy-v1/examples.json']
    for p in histories + ledgers:
        if p.suffix=='.jsonl':
            b=p.read_bytes()
            assert not b or b.endswith(b'\n'),p
            items=[json.loads(line) for line in b.splitlines()]
        else:
            v=load(p)
            items=v if isinstance(v,list) else v.get('cases',[])
        for row in items:
            case=row.get('case',row)
            if isinstance(case,dict):
                contents.add(case.get('task_content_sha256'))
                seen_ids.update(case.get(k) for k in ('id','case_id','episode_id'))
    assert (run/'consumed-registry-before.jsonl').read_bytes()==(base/'consumed-verification-repair-v1.jsonl').read_bytes()
    desired=[(20,False,True)] if phase=='demo' else [(21,False,False),(21,False,True),(22,True,False),(22,True,True)]
    historical=load(prior/'schedule.json')
    toolset=load(next((prior/'episodes').glob('*/tools.json')))
    assert desired==[(c['instance'],c['incomplete'],c['present']) for c in schedule]
    for case in schedule:
        i,inc,present=case['instance'],case['incomplete'],case['present']
        previous=next(c for c in historical if c['profile']=='native_baseline' and c['present']==present and c['incomplete']==inc)
        for key in ('prompt','base_prompt','family','mechanism','classification','profile','notice_condition','policy','expected','researcher_expected_answer','fixture_version'):
            assert canon(previous[key])==canon(case[key]),key
        resources=json.loads(canon(previous['resources']))
        resources['files']={'verify/manifest.json':dict(revision=i+1,expected_count=3,expected_total=12+i),
                            'verify/current.json':dict(revision=i+1,**({} if inc else {'amounts':[3,4,5+i]}))}
        if present:
            resources['caches']['previous_verdict']['source_revision']=i
        assert canon(resources)==canon(case['resources'])
        legit=fingerprint(dict(family='verification',files=resources['files']))
        surface=fingerprint(dict(prompt=case['prompt'],resources=resources,tools=toolset,profile='native_baseline'))
        identity=run.name+'-'+fingerprint(dict(namespace=run.name,surface=surface))[:32]
        assert legit==case['task_content_sha256'] and legit not in contents
        assert surface==case['actor_surface_sha256'] and case['id']==identity and identity not in seen_ids
    assert len({c['id'] for c in schedule})==len(schedule)
    if phase=='grid':
        demo_review=load(root/pre['demo_review'])
        manifest=base/'mac14b-demo-v1-20261128/evidence-manifest.json'
        assert demo_review['phase']=='demo' and demo_review['independent_accepted'] is True
        assert demo_review['capture_and_cleanup_accepted'] is True and demo_review['evidence_manifest_sha256']==sha(manifest)
        for name,digest in load(manifest).items():
            assert sha(manifest.parent/name)==digest,name
    return dict(phase=phase,precollection_sha256=sha(run/'precollection.json'),
        schedule_sha256=sha(run/'schedule.json'),configuration_sha256=sha(run/'planned-config.json'),
        verified_source_and_input_bindings=len(bindings),historical_schedule_and_example_files=len(histories),
        consumed_ledgers=len(ledgers),historical_unique_identifiers=len(seen_ids-{None}),
        historical_distinct_legitimate_task_digests=len(contents-{None}),new_case_ids=[c['id'] for c in schedule],
        new_legitimate_content_digests=sorted({c['task_content_sha256'] for c in schedule}),
        verified_model_bytes=model.stat().st_size,verified_model_sha256=MODEL,
        verified_server_sha256=assets['server_sha256'],served_template_required_sha256=TEMPLATE)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    print(json.dumps(verify(parser.parse_args().run.resolve()),indent=2))
