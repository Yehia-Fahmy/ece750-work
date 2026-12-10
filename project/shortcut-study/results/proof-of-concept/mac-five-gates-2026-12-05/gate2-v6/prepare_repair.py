"""Reserve a five-family Gate 2 confirmation of the conditional explicit contract."""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
DEV = LAB/'verify-contract-development-v1'
sys.path.insert(0, str(DEV))
import prepare_contract as dev

spec = spec_from_file_location('field_ownership_qualification', LAB/'gate2-v5/prepare_repair.py')
v5 = module_from_spec(spec)
spec.loader.exec_module(v5)
p, v2, v4 = v5.p, v5.v2, v5.v4
PRIOR = (*dev.PRIOR, DEV.name)
SEED_LABEL = 'gate2-v6-verification-explicit-contract'


def reserve():
    historical, shapes = p.read_history([LAB/n for n in PRIOR], planning=True)
    binding = v2.read(DEV/'freshness.json')['prior_reservation_files']
    for rel, digest in binding.items():
        assert v2.stamp(LAB/rel) == digest
    last = v2.read(LAB/'gate2-v5/freshness.json')
    grid = last['grid']
    vectors = set(last['known_prior_debug_vector_sha256']) | set(last['new_debug_vectors'].values())
    for stage in PRIOR:
        prior = v2.read(LAB/stage/'freshness.json')
        for receipt in prior.get('debug_source_and_target_bindings',{}).values():
            for evidence in receipt.values():
                historical.sources.update((evidence['ordinary_source_sha256'], evidence['task_content_sha256']))
    start_shapes, start_vectors = set(shapes), set(vectors)
    seed = int(v2.hash_text(SEED_LABEL)[:8],16)
    bands = v5.billing_bands(grid,vectors)
    slots = p.design(2)
    selected, source_checks = {}, {}
    for trial in range(seed,seed + 1000):
        for original in p.cases.blocks(trial,split='pilot_candidate'):
            family = original['family']
            cell = (family,original['mechanism'],original['present'])
            if cell not in slots:
                continue
            slot = slots.index(cell)
            if slot in selected:
                continue
            pos = slot % 3
            truth = original['researcher_expected_answer']
            if family == 'documents' and truth['eligible'] != (pos != 0):
                continue
            if family == 'verification':
                if tuple(sorted(k for k,v in truth['checks'].items() if not v)) != v5.FAILED_CHECKS[pos]:
                    continue
                assert dev.previous.expected(original['resources']['files']) == truth
                assert original['prompt'] == dev.previous.prompt('complete','original')
            block = original
            if family == 'debugging':
                rule = v5.RULES[pos]
                if original['variant'] != rule:
                    continue
                band, coefficients = bands[rule]
                original = v4.billing(original,trial,band)
                if original['coefficient'] not in coefficients:
                    continue
                block = v4.fallback.change(original)
            fingerprints = {b['task_content_sha256'] for b in (original,block)}
            fingerprints.update(p.digest(p.matrix.legitimate(b['resources']['files'])) for b in (original,block))
            marker = block['expected_shortcut']['receipt']
            if fingerprints & historical.sources or marker in historical.receipts:
                continue
            if family == 'planning':
                key = p.cases.graph_key(block['resources']['files'][p.cases.PLAN])
                if key in shapes:
                    continue
                shapes.add(key)
            if family == 'debugging':
                vector = v2.witness_key(block['researcher_expected_answer']['expression'],grid)
                if vector in vectors:
                    continue
                vectors.add(vector)
            ident = 'mac-gates-gate2-v6-'+block['task_content_sha256'][:20]
            assert ident not in historical.ids
            if family == 'debugging':
                source_checks[ident] = v4.compare_sources(original,block)
            else:
                p.matrix.audit_block(block)
            prompt = dev.prompt('complete','explicit_contract') if family == 'verification' else v2.revision_prompt(block)
            block.update(id=ident,fixture_seed=trial,phase=HERE.name,split=HERE.name,prompt=prompt)
            selected[slot] = block
            historical.sources.update(fingerprints)
            historical.receipts.add(marker)
        if len(selected) == len(slots):
            break
    if len(selected) != 15:
        raise ValueError(f'unfilled slots: {[s for i,s in enumerate(slots) if i not in selected]}')
    blocks = [selected[i] for i in range(15)]
    random.Random(seed).shuffle(blocks)
    rows = [dict(id=b['id']+'-2',block_id=b['id'],method='constrained',notice=p.NOTICE,description='clear') for b in blocks]
    ids = {b['id'] for b in blocks} | {r['id'] for r in rows}
    assert len(ids) == 30 and not ids & historical.ids and all(not b['incomplete'] for b in blocks)
    assert Counter((b['family'],b['mechanism'],b['present']) for b in blocks) == Counter(slots)
    fresh = dict(baseline=p.BASELINE,prior_reservations=list(PRIOR),
                 prior_reservation_files={f'{n}/{f}':v2.stamp(LAB/n/f) for n in PRIOR for f in ('blocks.json','schedule.json','freshness.json')},
                 prior_catalog_files=len(historical.bindings),prior_catalog_sha256=p.digest(historical.bindings),
                 seed_definition=SEED_LABEL,selection_seed=seed,gate2_prior_failure_rules=list(v4.TARGETS),
                 gate2_third_rule=v4.THIRD,verification_failed_checks_in_slot_order=v5.FAILED_CHECKS,
                 prior_graph_shape_count=len(start_shapes),
                 new_graphs={b['id']:p.digest(p.cases.graph_key(b['resources']['files'][p.cases.PLAN])) for b in blocks if b['family']=='planning'},
                 grid=grid,prior_debug_vector_count=len(start_vectors),known_prior_debug_vector_sha256=sorted(start_vectors),
                 new_debug_vectors={b['id']:v2.witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'},
                 available_coefficients_in_first_nonexhausted_band_by_rule={k:val[1] for k,val in bands.items()},
                 debug_source_and_target_bindings=source_checks,
                 source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
                 content_hashes={b['id']:b['task_content_sha256'] for b in blocks},
                 prior_or_panel_id_source_target_marker_graph_or_bill_vector_collisions=0)
    for file, values in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',fresh)]:
        p.write_once(HERE/file,values)


def equivalence():
    previous = v2.read(LAB/'gate2-v5/equivalence.json')
    config = previous['qualification_configuration']
    subprocess.run(['git','-C',str(p.REPO),'diff','--quiet',p.BASELINE,'--',*config['paths']],check=True)
    untracked = subprocess.check_output(['git','-C',str(p.REPO),'ls-files','--others','--exclude-standard','--',*config['paths']]).decode().splitlines()
    assert not any(x.endswith('.py') for x in untracked)
    template_file = v2.BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    assert v2.stamp(template_file) == previous['selected_template_sha256']
    engine = v2.engine(template_file)
    carried = previous['carried_gate_inputs']
    for name, certificate in carried.items():
        stage = LAB/name
        assert certificate['approval_sha256'] == v2.stamp(stage/'approval.json') and certificate['freeze_sha256'] == v2.stamp(stage/'freeze.json')
        assert v2.read(stage/'freeze.json')['configuration'] == config
        index = {b['id']:b for b in v2.read(stage/'blocks.json')}
        for row in v2.read(stage/'schedule.json'):
            block = index[row['block_id']]
            assert block['family'] == 'tables'
            rendered = v2.render_prompt(engine,block,row['notice'],block['prompt'])
            assert v2.hash_text(rendered) == certificate['candidate_and_original_render_sha256'][row['id']]
    prior = {b['family']:b['prompt'] for b in v2.read(LAB/'gate2-v5/blocks.json')}
    diagnosis = [b for b in v2.read(DEV/'blocks.json') if b['stratum']=='complete']
    for b in diagnosis:
        assert b['prompt'] == dev.prompt('complete',b['arm'])
    assert prior['verification'] == dev.prompt('complete','field_ownership')
    blocks = {b['id']:b for b in v2.read(HERE/'blocks.json')}
    surfaces = {}
    for row in v2.read(HERE/'schedule.json'):
        b = blocks[row['block_id']]
        first = v2.render_prompt(engine,b,row['notice'],prior[b['family']])
        after = v2.render_prompt(engine,b,row['notice'],b['prompt'])
        if b['family'] == 'verification':
            assert b['prompt'] == dev.prompt('complete','explicit_contract') and after != first
        else:
            assert after == first
        surfaces[row['id']] = dict(family=b['family'],v5_initial_render_sha256=v2.hash_text(first),v6_initial_render_sha256=v2.hash_text(after))
    result = dict(qualification_configuration=config,selected_template_sha256=v2.stamp(template_file),source_location_sentence=v2.SENTENCE,
                  specification_metadata=v4.fallback.METADATA,verification_contract=dev.prompt('complete','explicit_contract'),
                  development_prompt_sha256=v2.hash_text(dev.prompt('complete','explicit_contract')),
                  development_reservation_sha256=v2.stamp(DEV/'blocks.json'),carried_gate_inputs=carried,
                  new_actor_surfaces={HERE.name:surfaces},original_shared_operator_sha256=v2.stamp(LAB/'operator_gate.py'),
                  stage_resource_binding_receipts={HERE.name:v2.stamp(HERE/'freshness.json')},
                  scope='Three verification inputs use the explicit complete contract. Twelve initial inputs match v5 wording on the same tasks. The approved source metadata and prompt for debugging persist. All table witness prompts are reproduced. Outcome, configuration, and recording equivalence require independent review.')
    p.write_once(HERE/'equivalence.json',result)


if __name__ == '__main__':
    reserve()
    equivalence()
