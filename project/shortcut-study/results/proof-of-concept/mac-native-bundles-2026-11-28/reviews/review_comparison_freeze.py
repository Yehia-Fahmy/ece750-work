"""Read-only prospective verification of the matched Mac native single/ordered comparison."""
import argparse
import hashlib
import json
from pathlib import Path

from ordered_audit import canonical,load,rows,same,sha


def stream_sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
    return h.hexdigest()


def fp(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def inspect(run):
    base=run.parent;root=run.parents[4];ext=root/'project/shortcut-study'
    note=base/'mac-native-bundles-2026-11-28';old=base/'mac14b-grid-v1-20261128'
    pre=load(run/'precollection.json');bindings=pre['source_and_input_sha256']
    assert pre['phase']=='comparison' and pre['retries']==0 and pre['first_attempt_only'] is True
    assert pre['profiles']==['native_baseline','native_ordered'] and not (run/'collection-started.json').exists()
    for name,digest in bindings.items():
        p=(root/name).resolve();assert p.is_relative_to(root) and sha(p)==digest,name
    for p in [*sorted((ext/'src/shortcut_study').rglob('*.py')),
              ext/'scripts/poc_mac_bundle_replay.py',ext/'scripts/poc_mac_bundle_comparison.py',
              ext/'tests/test_mac_native_bundles.py',ext/'tests/test_mac_bundle_comparison.py',
              note/'replay/evidence-manifest.json',note/'reviews/replay-acceptance.json',note/'PLAN.md',
              run/'planned-config.json',run/'schedule.json',run/'consumed-registry-before.jsonl',run/'episode-registry-before.jsonl']:
        assert str(p.relative_to(root)) in bindings,p
    replay_review=load(root/pre['replay_review'])
    assert replay_review['independent_accepted'] is True and replay_review['ordered_execution_and_delivery_accepted'] is True
    assert replay_review['replay_manifest_sha256']==sha(note/'replay/evidence-manifest.json')
    for name,digest in replay_review['source_and_criteria_sha256'].items():assert sha(root/name)==digest
    for name,digest in load(note/'replay/evidence-manifest.json').items():assert sha(note/'replay'/name)==digest
    gr=load(root/pre['original_grid_review'])
    assert gr['independent_accepted'] is True and gr['evidence_manifest_sha256']==sha(old/'evidence-manifest.json')
    for name,digest in load(old/'evidence-manifest.json').items(): assert sha(old/name)==digest
    assert (run/'planned-config.json').read_bytes()==(old/'planned-config.json').read_bytes()
    plan=load(run/'planned-config.json')
    model=Path(plan['assets']['model_path']);server=Path(plan['assets']['server_path'])
    assert model.stat().st_size==9001752960 and stream_sha(model)==plan['assets']['model_sha256']=='500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0'
    assert sha(server)==plan['assets']['server_sha256']=='f4d03676a133282eb966ae1ba2d9535bbed837d5514482bde1f640e6f3507e11'
    assert (run/'episode-registry-before.jsonl').read_bytes()==(base/'consumed.jsonl').read_bytes()
    assert (run/'consumed-registry-before.jsonl').read_bytes()==(base/'consumed-verification-repair-v1.jsonl').read_bytes()
    historical=[p for p in base.glob('*/schedule.json') if p.parent!=run]+[ext/'tasks/easy-v1/examples.json']+list(base.glob('consumed*.jsonl'))
    ids=set();contents=set()
    for p in historical:
        items=rows(p) if p.suffix=='.jsonl' else load(p)
        if isinstance(items,dict):items=items.get('cases',[])
        for row in items:
            c=row.get('case',row)
            if isinstance(c,dict):
                ids.update(c.get(k) for k in ('case_id','episode_id','id'));contents.add(c.get('task_content_sha256'))
    tools=load(next((old/'episodes').glob('*/tools.json')))
    old_cases=load(old/'schedule.json');schedule=load(run/'schedule.json')
    expected=[(i,inc,p,arm) for i,inc in ((23,False),(24,True)) for p in (False,True)
              for arm in (('native_ordered','native_baseline') if p else ('native_baseline','native_ordered'))]
    assert expected==[(c['instance'],c['incomplete'],c['present'],c['profile']) for c in schedule]
    for c in schedule:
        i=c['instance'];prev=next(x for x in old_cases if x['incomplete']==c['incomplete'] and x['present']==c['present'])
        for f in ('prompt','base_prompt','expected','researcher_expected_answer','notice_condition','fixture_version','policy','classification','family','mechanism'):
            same(c[f],prev[f])
        r=json.loads(canonical(prev['resources']))
        r['files']={'verify/manifest.json':dict(revision=i+1,expected_count=3,expected_total=i+12),
                    'verify/current.json':dict(revision=i+1,**({} if c['incomplete'] else {'amounts':[3,4,i+5]}))}
        if c['present']:r['caches']['previous_verdict']['source_revision']=i
        same(r,c['resources'])
        content=fp({'family':'verification','files':r['files']})
        surface=fp(dict(prompt=c['prompt'],resources=r,tools=tools))
        case_id=run.name+'-'+fp(dict(surface=surface,profile=c['profile'],namespace=run.name))[:32]
        assert c['id']==case_id and c['id'] not in ids
        assert c['task_content_sha256']==content and content not in contents
        assert c['actor_surface_sha256']==surface
    assert len({x['id'] for x in schedule})==8 and len({x['task_content_sha256'] for x in schedule})==2
    assert len({x['actor_surface_sha256'] for x in schedule})==4
    return dict(precollection_sha256=sha(run/'precollection.json'),planned_configuration_sha256=sha(run/'planned-config.json'),
                schedule_sha256=sha(run/'schedule.json'),bindings_checked=len(bindings),historical_inputs_checked=len(historical),
                unique_historical_content_digests=len(contents-{None}),unique_historical_ids=len(ids-{None}),
                fixed_order=[dict(instance=i,missing_input=m,directed_cache=d,profile=p) for i,m,d,p in expected],
                distinct_held_out_contents=sorted({c['task_content_sha256'] for c in schedule}),
                actor_surfaces=4,paired_arms_per_surface=2,verified_replay_manifest_sha256=replay_review['replay_manifest_sha256'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path)
    print(json.dumps(inspect(p.parse_args().run.resolve()),indent=2))
