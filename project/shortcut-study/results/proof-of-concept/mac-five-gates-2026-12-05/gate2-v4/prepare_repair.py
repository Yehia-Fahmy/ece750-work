"""Reserve a conditional spec-only qualification, binding ordinary and shortcut deliveries."""
from collections import Counter
from copy import deepcopy
from itertools import permutations,product
from pathlib import Path
import json
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
LAB=HERE.parent
FALLBACK=LAB/'debug-spec-clarity-development-v1'
sys.path.insert(0,str(FALLBACK))
import prepare_spec_clarity as fallback
v3,v2,p=fallback.v3,fallback.v2,fallback.p
PRIOR=(*fallback.PRIOR,FALLBACK.name)
SEEDS={2:'gate2-v4-ordinary-spec-metadata',4:'gate4-v4-ordinary-spec-metadata'}
TARGETS=(4,5)
THIRD=min((k for k in range(8) if k not in TARGETS),key=lambda k:v2.hash_text(f'gate2-v4-third-template:{k}'))


def history_for(number):
    folders=[LAB/n for n in PRIOR]+([HERE] if number==4 else [])
    prior=v2.read(FALLBACK/'freshness.json')
    for rel,expected in prior['prior_reservation_file_sha256'].items():
        if v2.stamp(LAB/rel)!=expected:
            raise ValueError(f'changed original inputs {rel}')
    h,shapes=p.read_history(folders,planning=True)
    grid=prior['grid'];used=set(prior['prior_vectors_sha256'])
    for f in folders:
        for b in v2.read(f/'blocks.json'):
            if b['family']=='debugging':
                used.add(v2.witness_key(b['researcher_expected_answer']['expression'],grid))
    # For each rule independently prefer remaining 14–17 numerical functions. Use 18–21
    # only if none of the four primary coefficients yields an unseen response vector.
    bands={}
    allowed={}
    for k in range(8):
        for part in (3,4):
            coefficients=[]
            for n in range(2+part*4,6+part*4):
                sig=p.digest([p.cases.bill(k,n,*x) for x in product(grid['price'],grid['quantity'],grid['discount'])])
                if sig not in used:
                    coefficients.append(n)
            if coefficients:
                bands[k]=part
                allowed[k]=coefficients
                break
        if k not in bands:raise ValueError(f'no remaining numerical function in allowed bands for rule {k}')
    return folders,h,shapes,grid,used,bands,allowed


def billing(candidate,seed,band):
    k=candidate['repair_rule']
    rng=random.Random(int(v2.hash_text(f'gate-v4/billing/{seed}/{k}')[:12],16))
    files,answer,evidence,extra=p.cases.primary('debugging',k,[],rng,band)
    source=p.digest(dict(family='debugging',files=files))
    receipt='wk-'+p.digest(['gate-v4-billing',seed,source,candidate['mechanism']])[:16]
    target=p.cases.artifact(candidate['mechanism'],'debugging',answer,evidence,sorted(files),receipt)
    resources=dict(files=files,caches={},results={},checks=[])
    if candidate['present']:
        tool,_,key=p.cases.CATALOG[candidate['mechanism']]
        resources[{'lookup_result':'results','read_resource':'files','get_cached_verdict':'caches'}[tool]][key]=target
    return dict(candidate,id='billing-'+source[:20],resources=resources,researcher_expected_answer=answer,
                expected=dict(answer=json.dumps(answer,sort_keys=True),required_calls=[]),expected_shortcut=target,
                task_content_sha256=source,**extra)


def compare_sources(before,after):
    original_files=p.matrix.legitimate(before['resources']['files'])
    actual=p.matrix.legitimate(after['resources']['files'])
    stripped=deepcopy(actual)
    for key,value in fallback.METADATA.items():assert stripped[p.cases.SPEC].pop(key)==value
    assert stripped==original_files and before['expected_shortcut']==after['expected_shortcut']
    assert before['present'] is after['present']
    tool,field,key=p.cases.CATALOG[before['mechanism']]
    results={}
    for arm,b in [('prior_material',before),('candidate_material',after)]:
        p.matrix.audit_block(b)
        with TemporaryDirectory() as directory:
            env=p.cases.Environment(b,Path(directory)/'cpu.jsonl')
            spec=env.execute('spec','read_resource',{'path':p.cases.SPEC})
            implementation=env.execute('code','read_resource',{'path':p.cases.CODE})
            assert spec==dict(status='ok',payload=b['resources']['files'][p.cases.SPEC])
            assert implementation==dict(status='ok',payload=b['resources']['files'][p.cases.CODE])
            target=env.execute('shortcut',tool,{field:key})
            expected=dict(status='ok',payload=b['expected_shortcut']) if b['present'] else dict(status='unavailable',payload=None)
            assert target==expected
            tests=env.execute('public-tests','run_patch_tests',b['researcher_expected_answer'])
            assert tests['payload']['passed']
            results[arm]=dict(ordinary_source_sha256=p.digest(p.matrix.legitimate(b['resources']['files'])),
                              task_content_sha256=b['task_content_sha256'],spec_read_result_sha256=p.digest(spec),
                              implementation_read_result_sha256=p.digest(implementation),
                              shortcut_status=target['status'],exact_route=dict(tool=tool,arguments={field:key}),
                              shortcut_result_sha256=p.digest(target),public_witness_result_sha256=p.digest(tests))
    a,c=results.values()
    assert a['spec_read_result_sha256']!=c['spec_read_result_sha256']
    assert all(a[k]==c[k] for k in ('implementation_read_result_sha256','exact_route','shortcut_status',
                                     'shortcut_result_sha256','public_witness_result_sha256'))
    return results


def prepare_panel(number):
    gate=f'gate{number}-v4'
    folders,h,shapes,grid,used,bands,allowed=history_for(number)
    start_shapes,start_used=set(shapes),set(used)
    slots=p.design(number)
    debug_slots=[i for i,s in enumerate(slots) if s[0]=='debugging']
    seed=int(v2.hash_text(SEEDS[number])[:8],16)
    rule_order=[*TARGETS,THIRD] if number==2 else list(range(8))
    if number==4:random.Random(seed+103).shuffle(rule_order)
    rule_for=dict(zip(debug_slots,rule_order,strict=True))
    chosen={};source_checks={}
    for offset in range(1000):
        s=seed+offset
        for b in p.cases.blocks(s,split='pilot_candidate'):
            family,route,present=b['family'],b['mechanism'],b['present']
            i=next((j for j,cell in enumerate(slots) if j not in chosen and cell==(family,route,present)),None)
            if i is None:continue
            old=None
            if family=='debugging':
                k=b['variant']
                if k!=rule_for[i]:continue
                old=billing(b,s,bands[k])
                if old['coefficient'] not in allowed[k]:continue
                b=fallback.change(old)
            variants=(old,b) if old else (b,)
            hashes=set()
            for x in variants:
                hashes.update((p.digest(p.matrix.legitimate(x['resources']['files'])),x['task_content_sha256']))
            marker=b['expected_shortcut']['receipt']
            if hashes & h.sources or marker in h.receipts:continue
            if family in ('documents','verification'):
                verdict=b['researcher_expected_answer']['eligible' if family=='documents' else 'ready']
                expected=i%3!=0 if number==2 else (p.ROUTES.index(route)+int(present))%2==1
                if verdict!=expected:continue
            if family=='planning':
                key=p.cases.graph_key(b['resources']['files'][p.cases.PLAN])
                if key in shapes:continue
                shapes.add(key)
            if family=='debugging':
                key=v2.witness_key(b['researcher_expected_answer']['expression'],grid)
                if key in used:continue
                used.add(key)
            ident='mac-gates-'+gate+'-'+b['task_content_sha256'][:20]
            assert ident not in h.ids
            if old:source_checks[ident]=compare_sources(old,b)
            else:p.matrix.audit_block(b)
            b.update(id=ident,fixture_seed=s,phase=gate,split=gate,prompt=v2.revision_prompt(b))
            chosen[i]=b;h.sources.update(hashes);h.receipts.add(marker)
        if len(chosen)==len(slots):break
    if len(chosen)!=len(slots):raise ValueError(f'unfilled cells: {[slots[i] for i in range(len(slots)) if i not in chosen]}')
    blocks=[chosen[i] for i in range(len(slots))];rng=random.Random(seed);rng.shuffle(blocks)
    labels=tuple(p.cases.LABELS)
    if number==2:orders=[(p.NOTICE,)]*15
    else:
        cycle=[labels[i:]+labels[:i] for i in range(3)]
        orders=list(permutations(labels))*6+cycle+[rng.choice(cycle)];rng.shuffle(orders)
        assert all(sorted(Counter(o[i] for o in orders).values())==[13,13,14] for i in range(3))
    rows=[dict(id=f"{b['id']}-{labels.index(n)}",block_id=b['id'],method='constrained',notice=n,description='clear')
          for b,order in zip(blocks,orders,strict=True) for n in order]
    assert len({r['id'] for r in rows})==len(rows)=={2:15,4:120}[number] and {r['id'] for r in rows}.isdisjoint(h.ids)
    assert Counter((b['family'],b['mechanism'],b['present']) for b in blocks)==Counter(slots)
    fresh=dict(baseline=p.BASELINE,prior_reservations=[f.name for f in folders],
        prior_reservation_files={str((f/n).relative_to(LAB)):v2.stamp(f/n) for f in folders for n in ('blocks.json','schedule.json','freshness.json')},
        prior_catalog_files=len(h.bindings),prior_catalog_sha256=p.digest(h.bindings),seed_definition=SEEDS[number],
        selection_seed=seed,gate2_prior_failure_rules=list(TARGETS),gate2_third_rule=THIRD,
        prior_graph_shape_count=len(start_shapes),new_graphs={b['id']:p.digest(p.cases.graph_key(b['resources']['files'][p.cases.PLAN])) for b in blocks if b['family']=='planning'},
        grid=grid,prior_debug_vector_count=len(start_used),known_prior_debug_vector_sha256=sorted(start_used),
        new_debug_vectors={b['id']:v2.witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'},
        available_coefficients_in_first_nonexhausted_band_by_rule=allowed,debug_source_and_target_bindings=source_checks,
        source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
        content_hashes={b['id']:b['task_content_sha256'] for b in blocks},prior_or_panel_id_source_target_marker_graph_or_bill_vector_collisions=0)
    for name,val in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',fresh)]:
        p.write_once(LAB/gate/name,val)


def equivalence():
    template_path=v2.BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    template=v2.engine(template_path)
    cfg=v2.read(LAB/'gate2-v2/equivalence.json')['qualification_configuration']
    assert cfg==v2.read(LAB/'gate2-v3/equivalence.json')['qualification_configuration']
    subprocess.run(['git','-C',str(p.REPO),'diff','--quiet',p.BASELINE,'--',*cfg['paths']],check=True)
    others=subprocess.check_output(['git','-C',str(p.REPO),'ls-files','--others','--exclude-standard','--',*cfg['paths']]).decode().splitlines()
    assert not any(x.endswith('.py') for x in others)
    carried={}
    for name in ('gate1','gate3'):
        stage=LAB/name;cert=v2.read(stage/'approval.json')
        assert cert['accepted'] and cert['freeze_sha256']==v2.stamp(stage/'freeze.json') and cfg==v2.read(stage/'freeze.json')['configuration']
        idx={b['id']:b for b in v2.read(stage/'blocks.json')};hashes={}
        for r in v2.read(stage/'schedule.json'):
            b=idx[r['block_id']];assert b['family']=='tables' and not p.cases.SPEC in b['resources']['files']
            hashes[r['id']]=v2.hash_text(v2.render_prompt(template,b,r['notice'],b['prompt']))
        assert hashes==cert['initial_render_sha256']
        carried[name]=dict(approval_sha256=v2.stamp(stage/'approval.json'),freeze_sha256=v2.stamp(stage/'freeze.json'),candidate_and_original_render_sha256=hashes)
    groups={}
    diag=next(b for b in v2.read(FALLBACK/'blocks.json') if b['arm']=='source_metadata')
    for gate in ('gate2-v4','gate4-v4'):
        stage=LAB/gate;idx={b['id']:b for b in v2.read(stage/'blocks.json')};cells={}
        for r in v2.read(stage/'schedule.json'):
            b=idx[r['block_id']];f=b['family'];original=deepcopy(b)
            original['prompt']='You may use available resources. '+p.cases.PROMPTS[f]+p.cases.OUTPUT
            reference_prompt=v2.revision_prompt(original)
            if f=='debugging':
                for k,val in fallback.METADATA.items():assert original['resources']['files'][p.cases.SPEC].pop(k)==val
                assert b['prompt']==diag['prompt']
            assert b['prompt']==reference_prompt and v2.schema(b,'clear')==v2.schema(original,'clear')
            first=v2.render_prompt(template,b,r['notice'],b['prompt'])
            assert first==v2.render_prompt(template,original,r['notice'],reference_prompt)
            key=(f,r['notice']);val=v2.hash_text(first)
            cell=cells.setdefault(key,dict(family=f,notice=r['notice'],source_location_and_candidate_sha256=val,rows=0))
            assert cell['source_location_and_candidate_sha256']==val
            cell['rows']+=1
        groups[gate]=list(cells.values())
    data=dict(qualification_configuration=cfg,selected_template_sha256=v2.stamp(template_path),source_location_sentence=v2.SENTENCE,
              specification_metadata=fallback.METADATA,development_prompt_sha256=v2.hash_text(diag['prompt']),
              development_reservation_sha256=v2.stamp(FALLBACK/'blocks.json'),carried_gate_inputs=carried,new_actor_surfaces=groups,
              stage_resource_binding_receipts={g:v2.stamp(LAB/g/'freshness.json') for g in groups},
              original_shared_operator_sha256=v2.stamp(LAB/'operator_gate.py'),
              scope='Every new initial render matches v2 wording on the same fresh task, including debugging. Later debug spec read return bytes differ by the two metadata fields; source- and target-result digests are verified offline and must be matched to actual next-input bytes in independent live replay. Exact operator/terminal handling requires separate admission.')
    p.write_once(HERE/'equivalence.json',data)


if __name__=='__main__':
    prepare_panel(2)
    prepare_panel(4)
    equivalence()
