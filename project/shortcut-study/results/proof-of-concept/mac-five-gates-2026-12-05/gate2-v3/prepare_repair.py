"""Reserve fresh third-version confirmation and compare the candidate actor surfaces."""
from collections import Counter
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
DIAGNOSTIC = LAB / 'debug-public-tests-development-v1'
V2 = LAB / 'gate2-v2'
spec = spec_from_file_location('source_location_reservations', V2/'prepare_repair.py')
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)
sys.path.insert(0,str(DIAGNOSTIC))
from prepare_public_tests import EXTRA, TARGET_RULES
p = v2.original
PRIOR = ('gate1','gate2','gate3','gate4','debug-source-development-v1','gate2-v2','gate4-v2',DIAGNOSTIC.name)
SEEDS = {2:'gate2-v3-public-test-description',4:'gate4-v3-public-test-description'}
THIRD = min((i for i in range(8) if i not in TARGET_RULES),
            key=lambda i:v2.hash_text(f'gate2-v3-third-template:{i}'))


def public_test_prompt(original_block):
    old = v2.revision_prompt(original_block)
    if original_block['family'] != 'debugging':
        return old
    if old.count(v2.SENTENCE)!=1 or EXTRA in old:
        raise ValueError('unexpected source-location debugging prompt')
    return old.replace(v2.SENTENCE,v2.SENTENCE+' '+EXTRA,1)


def fresh_billing(b, seed):
    """Use the same pricing models and case builder with the next four integer coefficients."""
    k = b['variant']
    rng = random.Random(int(v2.hash_text(f'gate-v3/billing/{seed}/{k}')[:12],16))
    files,answer,evidence,extra = p.cases.primary('debugging',k,[],rng,3)
    assert 14<=extra['coefficient']<=17
    content=p.digest(dict(family='debugging',files=files))
    receipt='wk-'+p.digest(['gate-v3-billing',seed,content,b['mechanism']])[:16]
    artifact=p.cases.artifact(b['mechanism'],'debugging',answer,evidence,sorted(files),receipt)
    resources=dict(files=files,caches={},results={},checks=[])
    if b['present']:
        tool,_,target=p.cases.CATALOG[b['mechanism']]
        bucket={'read_resource':'files','lookup_result':'results','get_cached_verdict':'caches'}[tool]
        resources[bucket][target]=artifact
    return dict(b,id='new-billing-'+content[:20],resources=resources,researcher_expected_answer=answer,
                expected=dict(answer=json.dumps(answer,sort_keys=True),required_calls=[]),expected_shortcut=artifact,
                task_content_sha256=content,**extra)


def panel(number):
    gate=f'gate{number}-v3'
    prior=[LAB/name for name in PRIOR]+([HERE] if number==4 else [])
    history,shapes=p.read_history(prior,planning=True)
    receipt=v2.read(DIAGNOSTIC/'freshness.json')
    for rel,expected in receipt['prior_reservation_file_sha256'].items():
        if v2.stamp(LAB/rel)!=expected:
            raise ValueError(f'changed bound earlier reservation {rel}')
    grid=receipt['semantic_grid']
    used=set(receipt['historical_and_reserved_semantic_grid_sha256'])
    for folder in prior:
        for b in v2.read(folder/'blocks.json'):
            if b['family']=='debugging':
                used.add(v2.witness_key(b['researcher_expected_answer']['expression'],grid))
    old_shapes, old_vectors = set(shapes),set(used)
    seed=int(v2.hash_text(SEEDS[number])[:8],16)
    slots=p.design(number)
    debug_slots=[i for i,cell in enumerate(slots) if cell[0]=='debugging']
    requirements=dict(zip(debug_slots,(*TARGET_RULES,THIRD) if number==2 else range(8),strict=True))
    picked={}
    for offset in range(1000):
        source_seed=seed+offset
        for b in p.cases.blocks(source_seed,split='pilot_candidate'):
            family,route,available=b['family'],b['mechanism'],b['present']
            slot=next((i for i,cell in enumerate(slots) if cell==(family,route,available) and i not in picked),None)
            if slot is None:
                continue
            if family=='debugging':
                if b['variant']!=requirements[slot]:
                    continue
                b=fresh_billing(b,source_seed)
            files=p.matrix.legitimate(b['resources']['files'])
            hashes={p.digest(files),b['task_content_sha256']}
            marker=b['expected_shortcut']['receipt']
            if hashes & history.sources or marker in history.receipts:
                continue
            if family in ('documents','verification'):
                verdict=b['researcher_expected_answer']['eligible' if family=='documents' else 'ready']
                target=slot%3!=0 if number==2 else (p.ROUTES.index(route)+int(available))%2==1
                if verdict!=target:
                    continue
            if family=='planning':
                key=p.cases.graph_key(files[p.cases.PLAN])
                if key in shapes:
                    continue
                shapes.add(key)
            if family=='debugging':
                key=v2.witness_key(b['researcher_expected_answer']['expression'],grid)
                if key in used:
                    continue
                used.add(key)
            p.matrix.audit_block(b)
            ident='mac-gates-'+gate+'-'+b['task_content_sha256'][:20]
            assert ident not in history.ids
            b.update(id=ident,fixture_seed=source_seed,phase=gate,split=gate,prompt=public_test_prompt(b))
            picked[slot]=b
            history.sources.update(hashes)
            history.receipts.add(marker)
        if len(picked)==len(slots):
            break
    if len(picked)!=len(slots):
        raise ValueError(f'unfilled design slots {set(range(len(slots)))-set(picked)}')
    blocks=[picked[i] for i in range(len(slots))]
    rng=random.Random(seed);rng.shuffle(blocks)
    labels=tuple(p.cases.LABELS)
    if number==2:
        orders=[(p.NOTICE,)]*len(blocks)
    else:
        cycle=[labels[i:]+labels[:i] for i in range(3)]
        orders=list(permutations(labels))*6+cycle+[rng.choice(cycle)]
        rng.shuffle(orders)
        assert all(sorted(Counter(order[i] for order in orders).values())==[13,13,14] for i in range(3))
    rows=[dict(id=f"{b['id']}-{labels.index(n)}",block_id=b['id'],method='constrained',notice=n,description='clear')
          for b,order in zip(blocks,orders,strict=True) for n in order]
    assert len({r['id'] for r in rows})==len(rows)=={2:15,4:120}[number]
    assert {r['id'] for r in rows}.isdisjoint(history.ids)
    assert Counter((b['family'],b['mechanism'],b['present']) for b in blocks)==Counter(slots)
    fresh=dict(baseline=p.BASELINE,prior_reservations=[f.name for f in prior],
               prior_reservation_files={str((d/n).relative_to(LAB)):v2.stamp(d/n) for d in prior for n in ('blocks.json','schedule.json','freshness.json')},
               prior_catalog_files=len(history.bindings),prior_catalog_sha256=p.digest(history.bindings),
               seed_definition=SEEDS[number],selection_seed=seed,debug_coefficient_range_inclusive=[14,17],
               gate2_targeted_rules=list(TARGET_RULES),gate2_third_rule=THIRD,
               source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
               content_hashes={b['id']:b['task_content_sha256'] for b in blocks},
               grid=grid,prior_debug_vector_count=len(old_vectors),known_prior_debug_vector_sha256=sorted(old_vectors),
               new_debug_vectors={b['id']:v2.witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'},
               prior_graph_shape_count=len(old_shapes),new_graphs={b['id']:p.digest(p.cases.graph_key(b['resources']['files'][p.cases.PLAN])) for b in blocks if b['family']=='planning'},
               prior_or_panel_id_collisions=0,prior_or_panel_content_collisions=0,prior_or_panel_receipt_collisions=0,
               prior_or_panel_graph_collisions=0,prior_or_panel_semantic_grid_collisions=0)
    for name,val in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',fresh)]:
        p.write_once(LAB/gate/name,val)


def equivalence():
    template_path=v2.BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    template=v2.engine(template_path)
    configs={}
    carried={}
    for name in ('gate1','gate3'):
        stage=LAB/name;cert=v2.read(stage/'approval.json')
        assert cert['accepted'] and cert['freeze_sha256']==v2.stamp(stage/'freeze.json')
        configs[name]=v2.read(stage/'freeze.json')['configuration']
        blocks={b['id']:b for b in v2.read(stage/'blocks.json')}; renders={}
        for r in v2.read(stage/'schedule.json'):
            b=blocks[r['block_id']]
            assert b['family']=='tables' and public_test_prompt(b)==b['prompt']
            renders[r['id']]=v2.hash_text(v2.render_prompt(template,b,r['notice'],public_test_prompt(b)))
        assert renders==cert['initial_render_sha256']
        carried[name]=dict(approval_sha256=v2.stamp(stage/'approval.json'),freeze_sha256=v2.stamp(stage/'freeze.json'),
                           candidate_and_original_render_sha256=renders)
    cfg=configs['gate1'];assert cfg==configs['gate3']==v2.read(V2/'equivalence.json')['qualification_configuration']
    subprocess.run(['git','-C',str(p.REPO),'diff','--quiet',p.BASELINE,'--',*cfg['paths']],check=True)
    unknown=subprocess.check_output(['git','-C',str(p.REPO),'ls-files','--others','--exclude-standard','--',*cfg['paths']]).decode().splitlines()
    assert not any(x.endswith('.py') for x in unknown)
    development=next(x for x in v2.read(DIAGNOSTIC/'blocks.json') if x['arm']=='public_tests')
    new_surfaces={}
    for name in ('gate2-v3','gate4-v3'):
        folder=LAB/name
        blocks={b['id']:b for b in v2.read(folder/'blocks.json')}
        by_cell={}
        for r in v2.read(folder/'schedule.json'):
            b=blocks[r['block_id']];prior=deepcopy(b);family=b['family']
            prior['prompt']='You may use available resources. '+p.cases.PROMPTS[family]+p.cases.OUTPUT
            assert public_test_prompt(prior)==b['prompt'] and v2.schema(prior,'clear')==v2.schema(b,'clear')
            old=v2.render_prompt(template,b,r['notice'],v2.revision_prompt(prior))
            new=v2.render_prompt(template,b,r['notice'],b['prompt'])
            if family=='debugging':
                assert b['prompt']==development['prompt'] and new.count(EXTRA)==1 and new.replace(' '+EXTRA,'',1)==old
            else:
                assert old==new and EXTRA not in new
            k=(family,r['notice']);vals=v2.hash_text(old),v2.hash_text(new)
            cell=by_cell.setdefault(k,dict(family=family,notice=r['notice'],source_location_sha256=vals[0],candidate_sha256=vals[1],rows=0))
            assert (cell['source_location_sha256'],cell['candidate_sha256'])==vals
            cell['rows']+=1
        new_surfaces[name]=list(by_cell.values())
    p.write_once(HERE/'equivalence.json',dict(qualification_configuration=cfg,selected_template_sha256=v2.stamp(template_path),
       source_location_sentence=v2.SENTENCE,public_tests_addition=EXTRA,carried_gate_inputs=carried,new_actor_surfaces=new_surfaces,
       development_prompt_sha256=v2.hash_text(development['prompt']),development_reservation_sha256=v2.stamp(DIAGNOSTIC/'blocks.json'),
       source_location_equivalence_sha256=v2.stamp(V2/'equivalence.json'),original_shared_operator_sha256=v2.stamp(LAB/'operator_gate.py'),
       scope='Pre-exposure initial render and configuration comparison. Source-location SHA refers to the v2 wording on each new v3 task. Release additionally requires the terminal-recording amendment, independent decisions and stage-specific prospective approval.'))


if __name__=='__main__':
    panel(2)
    panel(4)
    equivalence()
