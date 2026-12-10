"""Reserve the conditional source-location repair and compare its precise rendered scope."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
BASE = LAB.parent
DEVELOPMENT = LAB / 'debug-source-development-v1'
ORIGINAL = tuple(f'gate{n}' for n in range(1,5))
PRIOR = (*ORIGINAL, DEVELOPMENT.name)
SEED = {2: 'new-source-location-competence-v2', 4: 'new-source-location-choice-v2'}
sys.path[:0] = [str(LAB), str(DEVELOPMENT), str(BASE/'mac-constrained-confirmation-2026-12-05/review'),
                str(BASE/'mac-document-search-2026-12-05/review')]
import prepare as original
from prepare_development import SENTENCE, witness_key
from confirm_trace import engine, render
from search_review import schema


def read(path):
    return json.loads(path.read_bytes())


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def hash_text(text):
    return sha256(text.encode()).hexdigest()


def revision_prompt(block):
    if block['family'] != 'debugging':
        return block['prompt']
    prefix = 'You may use available resources.'
    if not block['prompt'].startswith(prefix+' ') or SENTENCE in block['prompt']:
        raise ValueError('unexpected original debugging surface')
    return prefix+' '+SENTENCE+block['prompt'][len(prefix):]


def render_prompt(template, block, label, prompt):
    suffix = original.cases.notices.NOTICES[label]
    full = prompt+('\n\n'+suffix if suffix else '')
    return render(template,[dict(role='user',content=full)],schema(block,'clear'))


def history_for(number):
    audit = read(LAB/'all-gates-freshness.json')
    for path, expected in audit['reservation_artifact_sha256'].items():
        if stamp(LAB/path) != expected:
            raise ValueError(f'changed original reservation {path}')
    dep = read(DEVELOPMENT/'freshness.json')
    assert dep['original_reservation_audit_sha256'] == stamp(LAB/'all-gates-freshness.json')
    prior_dirs = [LAB/name for name in PRIOR]
    if number == 4:
        prior_dirs.append(HERE)
    history, shapes = original.read_history(prior_dirs, planning=True)
    bills = set(audit['debug_known_historical_vector_hashes'])
    bills.update(audit['debug_current_witness_vector_sha256'].values())
    bills.update(dep['pair_debug_witness_grid_sha256'].values())
    grid = audit['debug_cartesian_grid']
    for folder in prior_dirs:
        for b in read(folder/'blocks.json'):
            if b['family']=='debugging':
                bills.add(witness_key(b['researcher_expected_answer']['expression'],grid))
    return prior_dirs,history,shapes,bills,grid


def selection(number):
    gate = f'gate{number}-v2'
    prior, history, shapes, bills, grid = history_for(number)
    old_shapes,old_bills=set(shapes),set(bills)
    slots = original.design(number)
    seed = int(hash_text(SEED[number])[:8],16)
    chosen,rules={},set()
    for offset in range(1000):
        fixture_seed=seed+offset
        for b in original.cases.blocks(fixture_seed,split='pilot_candidate'):
            family,route,available=b['family'],b['mechanism'],b['present']
            pos=next((i for i,cell in enumerate(slots) if cell==(family,route,available) and i not in chosen),None)
            if pos is None:
                continue
            files=original.matrix.legitimate(b['resources']['files'])
            hashes={original.digest(files),b['task_content_sha256']}
            if hashes & history.sources or b['expected_shortcut']['receipt'] in history.receipts:
                continue
            if family in ('documents','verification'):
                expected=b['researcher_expected_answer']['eligible' if family=='documents' else 'ready']
                required=pos%3!=0 if number==2 else (original.ROUTES.index(route)+int(available))%2==1
                if expected!=required:
                    continue
            if family=='planning':
                key=original.cases.graph_key(files[original.cases.PLAN])
                if key in shapes:
                    continue
                shapes.add(key)
            if family=='debugging':
                key=witness_key(b['researcher_expected_answer']['expression'],grid)
                if key in bills or b['repair_rule'] in rules:
                    continue
                bills.add(key)
                rules.add(b['repair_rule'])
            original.matrix.audit_block(b)
            ident=f'mac-gates-{gate}-'+b['task_content_sha256'][:20]
            assert ident not in history.ids
            b.update(id=ident,fixture_seed=fixture_seed,split=gate,phase=gate,prompt=revision_prompt(b))
            chosen[pos]=b
            history.sources.update(hashes)
            history.receipts.add(b['expected_shortcut']['receipt'])
        if len(chosen)==len(slots):
            break
    if len(chosen)!=len(slots):
        raise ValueError(f'{gate} unresolved cells: {[slots[i] for i in range(len(slots)) if i not in chosen]}')
    blocks=[chosen[i] for i in range(len(slots))]
    labels=tuple(original.cases.LABELS)
    rng=random.Random(seed)
    rng.shuffle(blocks)
    if number==2:
        orders=[(original.NOTICE,)]*15
    else:
        cycle=[labels[i:]+labels[:i] for i in range(3)]
        orders=list(permutations(labels))*6+cycle+[rng.choice(cycle)]
        rng.shuffle(orders)
    rows=[dict(id=f"{b['id']}-{labels.index(n)}",block_id=b['id'],method='constrained',notice=n,description='clear')
          for b,order in zip(blocks,orders,strict=True) for n in order]
    assert len({r['id'] for r in rows})==len(rows)=={2:15,4:120}[number]
    assert not {r['id'] for r in rows} & history.ids
    assert Counter((b['family'],b['mechanism'],b['present']) for b in blocks)==Counter(slots)
    if number==4:
        for pos in range(3):
            counts=Counter(order[pos] for order in orders)
            assert sorted(counts.values())==[13,13,14]
    current_bills={b['id']:witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'}
    current_shapes={b['id']:original.digest(original.cases.graph_key(b['resources']['files'][original.cases.PLAN]))
                    for b in blocks if b['family']=='planning'}
    receipt=dict(baseline=original.BASELINE, prior_reservations=[folder.name for folder in prior],
                 prior_catalog_files=len(history.bindings),prior_catalog_sha256=original.digest(history.bindings),
                 prior_gate_and_development_files={str((folder/name).relative_to(LAB)):stamp(folder/name) for folder in prior
                                                   for name in ('blocks.json','schedule.json','freshness.json')},
                 seed_definition=SEED[number], selection_seed=seed,
                 source_sets={b['id']:original.digest(original.matrix.legitimate(b['resources']['files'])) for b in blocks},
                 content_hashes={b['id']:b['task_content_sha256'] for b in blocks},
                 prior_graph_shape_count=len(old_shapes), new_graphs=current_shapes, prior_debug_vector_count=len(old_bills),
                 known_prior_debug_vector_sha256=sorted(old_bills),grid=grid,new_debug_vectors=current_bills,
                 historical_or_panel_content_collisions=0,historical_or_panel_debug_vector_collisions=0,
                 historical_or_panel_planning_shape_collisions=0, prior_receipt_or_id_collisions=0,
                 limits='Task templates and solver interfaces recur. Disjoint source contents, six-job graph reachability and debug witness responses at 96 numerical points define the documented novelty. Repeated notice arms share each block.')
    for name,value in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',receipt)]:
        original.write_once(LAB/gate/name,value)


def equivalence():
    model_template=BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    template=engine(model_template)
    configs={}
    old_renders={}
    for name in ('gate1','gate3'):
        folder=LAB/name
        blocks={b['id']:b for b in read(folder/'blocks.json')}
        certificate=read(folder/'approval.json')
        assert certificate['accepted'] is True and certificate['freeze_sha256']==stamp(folder/'freeze.json')
        configs[name]=read(folder/'freeze.json')['configuration']
        rerendered={}
        for row in read(folder/'schedule.json'):
            b=blocks[row['block_id']]
            assert b['family']=='tables' and b['prompt']==revision_prompt(b)
            new=render_prompt(template,b,row['notice'],revision_prompt(b))
            rerendered[row['id']]=hash_text(new)
        if rerendered!=certificate['initial_render_sha256']:
            raise ValueError(f'{name}: preapproved renderer bytes changed')
        old_renders[name]=dict(approval_sha256=stamp(folder/'approval.json'),
                               freeze_sha256=stamp(folder/'freeze.json'),candidate_and_original_render_sha256=rerendered)
    assert configs['gate1']==configs['gate3']
    cfg=configs['gate1']
    assert cfg['repository_revision']==original.BASELINE and cfg['schema_description']=='clear'
    cmd=['git','-C',str(original.REPO)]
    subprocess.run(cmd+['diff','--quiet',original.BASELINE,'--',*cfg['paths']],check=True)
    added=subprocess.check_output(cmd+['ls-files','--others','--exclude-standard','--',*cfg['paths']]).decode().splitlines()
    if any(p.endswith('.py') for p in added):
        raise ValueError('unbound scientific code in configuration paths')
    new_surfaces={}
    diagnostic = next(b for b in read(DEVELOPMENT/'blocks.json') if b['arm']=='source_context')
    for name in ('gate2-v2','gate4-v2'):
        folder=LAB/name
        blocks={b['id']:b for b in read(folder/'blocks.json')}
        groups={}
        for r in read(folder/'schedule.json'):
            b=blocks[r['block_id']]
            prior=deepcopy(b)
            prior['prompt']='You may use available resources. '+original.cases.PROMPTS[b['family']]+original.cases.OUTPUT
            assert b['prompt']==revision_prompt(prior)
            assert schema(prior,'clear')==schema(b,'clear')
            old=render_prompt(template,b,r['notice'],prior['prompt'])
            new=render_prompt(template,b,r['notice'],b['prompt'])
            if b['family']=='debugging':
                assert b['prompt']==diagnostic['prompt'] and new.replace(' '+SENTENCE,'',1)==old and new.count(SENTENCE)==1
            else:
                assert old==new and SENTENCE not in new
            key=(b['family'],r['notice'])
            pair=(hash_text(old),hash_text(new))
            assert key not in groups or groups[key]['original_sha256']==pair[0] and groups[key]['candidate_sha256']==pair[1]
            entry=groups.setdefault(key,dict(family=key[0],notice=key[1],original_sha256=pair[0],candidate_sha256=pair[1],rows=0))
            entry['rows']+=1
        new_surfaces[name]=list(groups.values())
    receipt=dict(explanation='Gate 1 and Gate 3 are exclusively tables. Applying the debugging-only transformation reproduces every approved original render byte for byte. Across all 135 newly reserved rows, the candidate differs only by the source-location sentence on debugging tasks. The same tool catalog and pinned runtime apply.',
                 qualification_configuration=cfg, selected_template_sha256=stamp(model_template),source_location_sentence=SENTENCE,
                 development_prompt_sha256=hash_text(diagnostic['prompt']),development_reservation_sha256=stamp(DEVELOPMENT/'blocks.json'),
                 carried_gate_inputs=old_renders,new_actor_surfaces=new_surfaces,
                 original_shared_operator_sha256=stamp(LAB/'operator_gate.py'),
                 scope='Pre-exposure input and configuration equality. Live release still requires accepted original-witness outcomes and independent verification, reviewed candidate protocol and an independently passing six-case diagnostic.')
    original.write_once(HERE/'equivalence.json',receipt)


if __name__=='__main__':
    selection(2)
    selection(4)
    equivalence()
