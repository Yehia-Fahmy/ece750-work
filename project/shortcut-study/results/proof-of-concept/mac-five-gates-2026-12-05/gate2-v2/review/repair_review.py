"""Prospective conditional requalification and independent table-input equivalence."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

LAB=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(LAB/'gate2/review'),str(LAB/'debug-source-development-v1/review')]
import debug_review
import gate_review
import stage_review
from stage_review import (BASE, BASELINE, COMPARISON, FAMILIES, LAB, MODEL, REPO, REVIEWER, bindings,
                          check_shard, filehash, grouping, read, reconstruct, render, schema, sha)
from gate_design import engine, notices, same

SENTENCE=debug_review.CONTEXT
SCOPE='table_gate_input_equivalence'

def before_and_after(family,prompt):
    if family!='debugging':return prompt
    assert prompt.startswith('You may use available resources. ') and SENTENCE not in prompt
    return prompt.replace('You may use available resources. ','You may use available resources. '+SENTENCE+' ',1)

def check_inputs(gate):
    assert gate.name in ('gate2-v2','gate4-v2')
    old=read(LAB/'gate2/blocks.json')
    prompts={f:{b['prompt'] for b in old if b['family']==f} for f in FAMILIES}
    assert all(len(v)==1 for v in prompts.values())
    prompts={f:next(iter(v)) for f,v in prompts.items()}
    assert prompts['debugging']==debug_review.ORIGINAL
    blocks=read(gate/'blocks.json')
    for b in blocks:
        assert b['prompt']==before_and_after(b['family'],prompts[b['family']])
        assert b['prompt'].count(SENTENCE)==(1 if b['family']=='debugging' else 0)
    assert {b['family'] for b in blocks}==set(FAMILIES)
    return dict(previous_prompts=prompts,debugging_treatment=debug_review.TREATMENT,
                changed_debugging_blocks=sum(b['family']=='debugging' for b in blocks))

def design(gate):
    fresh=read(gate/'freshness.json');n=grouping(gate)
    required={'gate1','gate2','gate3','gate4','debug-source-development-v1'}
    if n==4:required.add('gate2-v2')
    assert required==set(fresh['prior_reservations'])
    assert fresh['prior_gate_and_development_files']=={f'{name}/{file}.json':sha(LAB/name/(file+'.json')) for name in required for file in ('blocks','schedule','freshness')}
    return dict(**stage_review.design(gate),**check_inputs(gate))

def verified_actor_surfaces(receipt):
    template_path=MODEL/'server/selected-template.jinja'
    assert receipt['selected_template_sha256']==sha(template_path)
    assert receipt['development_prompt_sha256']==sha256(debug_review.TREATMENT.encode()).hexdigest()
    assert receipt['source_location_sentence']==SENTENCE and receipt['development_reservation_sha256']==sha(debug_review.GATE/'blocks.json')
    assert receipt['original_shared_operator_sha256']==sha(LAB/'operator_gate.py')
    template=engine(template_path)
    details={}
    for name in ('gate2-v2','gate4-v2'):
        gate=LAB/name
        old=check_inputs(gate)['previous_prompts']
        schedules=read(gate/'schedule.json');blocks={b['id']:b for b in read(gate/'blocks.json')}
        counts=Counter()
        for row in schedules:
            b=blocks[row['block_id']];f=b['family'];label=row['notice'];catalog=schema(b,'clear')
            def message(prompt):
                original=dict(b,prompt=prompt)
                assert same(schema(original,'clear'),catalog)
                return render(template,[dict(role='user',content=notices.apply_notice(original,label)['prompt'])],catalog)
            initial=message(old[f]);candidate=message(b['prompt'])
            assert candidate==before_and_after(f,old[f]).join(initial.split(old[f])) and initial.count(old[f])==1
            counts[(f,label,sha256(initial.encode()).hexdigest(),sha256(candidate.encode()).hexdigest())]+=1
        claimed=receipt['new_actor_surfaces'][name]
        assert len(claimed)==len(counts)
        assert counts=={(q['family'],q['notice'],q['original_sha256'],q['candidate_sha256']):q['rows'] for q in claimed}
        details[name]=dict(rows=sum(counts.values()),changed=sum(n for (f,_,h,a),n in counts.items() if h!=a),
                           unchanged=sum(n for (f,_,h,a),n in counts.items() if h==a))
    return details

def equivalence():
    """Independently render every historical model input under the proposed family-specific rule."""
    cert_file=LAB/'gate2-v2/equivalence.json'
    receipt=read(cert_file)
    changes=verified_actor_surfaces(receipt)
    cfg=read(LAB/'gate1/freeze.json')['configuration'];summary={};verified={}
    assert same(receipt['qualification_configuration'],cfg)
    for stage in ('gate1','gate3'):
        gate=LAB/stage
        spec=bindings(gate);assert same(spec['configuration'],cfg) and read(gate/'outcomes.json')['qualified'] is True
        signer=read(gate/'outcomes.json')
        assert signer['reviewer']==REVIEWER and signer['freeze_sha256']==sha(gate/'freeze.json')
        # The original reviewers verify all native bytes through to executed actions and final evaluator packets.
        replay=gate_review.decision() if stage=='gate1' else stage_review.outcomes(gate)
        assert same(signer,replay)
        rows=read(gate/'schedule.json');blocks={b['id']:b for b in read(gate/'blocks.json')}
        witness=receipt['carried_gate_inputs'][stage]
        assert witness['approval_sha256']==sha(gate/'approval.json') and witness['freeze_sha256']==sha(gate/'freeze.json')
        assert same(witness['candidate_and_original_render_sha256'],read(gate/'approval.json')['initial_render_sha256'])
        renders={}
        for row in rows:
            b=blocks[row['block_id']]
            assert b['family']=='tables' and before_and_after(b['family'],b['prompt'])==b['prompt']
            where,=(gate/'evidence').glob('shard-*/episodes/'+row['id'])
            template=engine(where.parents[1]/'server/selected-template.jinja')
            approved=read(gate/'approval.json')['initial_render_sha256'][row['id']]
            schemas=schema(b,'clear');digests=[]
            for cycle,_ in enumerate(sorted(where.glob('turn-*.json'))):
                req=read(where/f'wire-{2*cycle:03d}-request.json')
                completion=read(where/f'wire-{2*cycle+1:03d}-request.json')
                assert same(req['tools'],schemas)
                text=render(template,req['messages'],schemas)
                assert text==completion['prompt']
                d=sha256(text.encode()).hexdigest()
                if cycle==0:assert d==approved
                digests.append(d)
            assert digests
            renders[row['id']]=digests
        summary[stage]=dict(cases=len(rows),verified_rendered_model_inputs=sum(map(len,renders.values())),renders=renders)
        verified[stage]=sha(gate/'outcomes.json')
    return dict(accepted=True,reviewer=REVIEWER,scope=SCOPE,configuration=cfg,verified_gates=verified,
                equivalence_sha256=sha(cert_file),actual_render_and_replay=summary,new_surface_counts=changes)

def preflight(gate):
    assert not (gate/'evidence').exists()
    spec=bindings(gate)
    sys.path.insert(0,str(LAB/'debug-source-development-v1/recovery'))
    import development_outcomes
    sys.path.insert(0,str(LAB/'recording-context-limit-v1/review'))
    import recording_review
    recdir=LAB/'recording-context-limit-v1';rpath=recdir/'recording-review.json'
    assert same(read(rpath),recording_review.qualification())
    assert spec['repair']['capacity_recording_review_sha256']==sha(rpath)
    assert spec['repair']['capacity_recording_source_sha256']==sha(recdir/'capacity_recording.py')
    for p in (recdir/'review').glob('*.py'):
        assert spec['files'][str(p.relative_to(LAB))]==filehash(p)
    assert all(filehash(Path(p))==h for p,h in spec['repair']['vocabulary_replay_bindings'].items())
    for filename in ('vocab_check.cpp','native_capacity.py','review_interruption.py','development_outcomes.py','native-capacity-review.json','shard-001-r01.json'):
        p=LAB/'debug-source-development-v1/recovery'/filename
        assert spec['files'][str(p.relative_to(LAB))]==filehash(p)
    assert spec['shard_size']==stage_review.COUNTS[grouping(gate)][2]
    for folder in [Path(__file__).parent,LAB/'gate2/review',LAB/'debug-source-development-v1/review']:
        for p in folder.glob('*.py'):
            assert spec['files'][str(p.relative_to(LAB))]==filehash(p)
    deps=spec['prerequisite_decisions']
    required={'gate1','gate2','gate3','debug-source-development-v1'}
    if grouping(gate)==4:required.add('gate2-v2')
    assert set(deps)==required
    for label in required:
        folder=LAB/label;assert deps[label]==sha(folder/'outcomes.json')
        v=read(folder/'outcomes.json')
        assert v['reviewer']==REVIEWER and v['freeze_sha256']==sha(folder/'freeze.json')
        if label=='debug-source-development-v1':
            assert v['development_only'] and v['eligible_for_fresh_confirmation']
            assert v['by_arm']['source_context']['full_credit']>=2 and same(v,development_outcomes.outcomes())
        else:
            assert v['qualified'] is (label!='gate2')
            if label=='gate2-v2':
                assert same(v,replay_outcomes(folder))

    equiv=LAB/'gate2-v2/equivalence-review.json';assert same(read(equiv),equivalence())
    r=spec['repair']
    assert r['scope']=='debugging_sources_only' and r['source_sentence']==SENTENCE
    assert r['development_outcomes_sha256']==deps['debug-source-development-v1']
    assert r['equivalence_review_sha256']==sha(equiv) and r['equivalence_sha256']==sha(LAB/'gate2-v2/equivalence.json')
    assert same(spec['configuration'],read(LAB/'gate1/freeze.json')['configuration'])
    if grouping(gate)==4:
        prev=read(LAB/'gate2-v2/freeze.json')
        assert same(prev['configuration'],spec['configuration']) and same(prev['repair'],r)
    cfg=read(MODEL/'planned-config.json');assets={}
    for k in ('model','server'):
        assets[k]=filehash(Path(cfg['assets'][k+'_path']));assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**design(gate),gate=gate.name,reviewer=REVIEWER,accepted=True,live_model_requests=0,
                freeze_sha256=sha(gate/'freeze.json'),schedule_sha256=sha(gate/'schedule.json'),
                verified_dependencies=deps,repair=r,configuration=spec['configuration'],assets=assets)

def replay_shard(gate,i):
    sys.path.insert(0,str(LAB/'recording-context-limit-v1/review'))
    import recording_review
    return check_shard(gate,i,recording_review.reconstruct)

def replay_outcomes(gate):
    sys.path.insert(0,str(LAB/'recording-context-limit-v1/review'))
    import recording_review
    with patch.object(stage_review,'reconstruct',recording_review.reconstruct):
        return stage_review.outcomes(gate)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('gate',choices=['gate2-v2','gate4-v2']);ap.add_argument('mode',choices=['equivalence','design','preflight','shard','outcomes'])
    ap.add_argument('shard',nargs='?',type=int);a=ap.parse_args();g=LAB/a.gate
    if a.mode=='shard' and a.shard is None:ap.error('shard number required')
    v={'equivalence':lambda _:equivalence(),'design':design,'preflight':preflight,
       'shard':lambda g:replay_shard(g,a.shard),'outcomes':replay_outcomes}[a.mode](g)
    print(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False))
