"""Reserve the fresh complete-only Gate 2 confirmation for field-ownership wording."""
from collections import Counter
from itertools import product
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
DEV = LAB / 'verify-fields-development-v1'
sys.path.insert(0, str(DEV))
import prepare_verify as dev

v4, v2, p = dev.v4, dev.v2, dev.p
PRIOR = (*dev.PRIOR, DEV.name)
SEED_LABEL = 'gate2-v5-verification-field-ownership'
FAILED_CHECKS = ((), ('row_count',), ('total',))
RULES = (*v4.TARGETS, v4.THIRD)


def inventory():
    historical, shapes = p.read_history([LAB / n for n in PRIOR], planning=True)
    locked = v2.read(DEV / 'freshness.json')['prior_reservation_files']
    for relative, digest in locked.items():
        assert v2.stamp(LAB / relative) == digest
    previous = v2.read(LAB / 'gate4-v4/freshness.json')
    grid = previous['grid']
    vectors = set(previous['known_prior_debug_vector_sha256'])
    for name in PRIOR:
        for block in v2.read(LAB / name / 'blocks.json'):
            if block['family'] == 'debugging':
                vectors.add(v2.witness_key(block['researcher_expected_answer']['expression'], grid))
        document = v2.read(LAB / name / 'freshness.json')
        for proof in document.get('debug_source_and_target_bindings', {}).values():
            for material in proof.values():
                historical.sources.update((material['ordinary_source_sha256'], material['task_content_sha256']))
    return historical, shapes, grid, vectors


def billing_bands(grid, used):
    allowed = {}
    for rule in RULES:
        for band in (3, 4, 5):
            coefficients = []
            for n in range(2 + band * 4, 6 + band * 4):
                cases = product(grid['price'], grid['quantity'], grid['discount'])
                if p.digest([p.cases.bill(rule, n, *args) for args in cases]) not in used:
                    coefficients.append(n)
            if coefficients:
                allowed[rule] = (band, coefficients)
                break
        else:
            raise ValueError(f'no fresh billing coefficient for rule {rule}')
    return allowed


def reserve():
    history, shapes, grid, vectors = inventory()
    old_shapes, old_vectors = set(shapes), set(vectors)
    bands = billing_bands(grid, vectors)
    seed = int(v2.hash_text(SEED_LABEL)[:8], 16)
    design = p.design(2)
    selected = {}
    source_checks = {}
    for trial in range(seed, seed + 1000):
        for block in p.cases.blocks(trial, split='pilot_candidate'):
            family = block['family']
            cell = (family, block['mechanism'], block['present'])
            if cell not in design:
                continue
            slot = design.index(cell)
            if slot in selected:
                continue
            old = None
            pos = slot % 3
            if family == 'documents' and block['researcher_expected_answer']['eligible'] != (pos != 0):
                continue
            if family == 'verification':
                checks = block['researcher_expected_answer']['checks']
                if tuple(sorted(name for name, passed in checks.items() if not passed)) != FAILED_CHECKS[pos]:
                    continue
                assert block['prompt'] == dev.prompt('complete', 'original')
            if family == 'debugging':
                rule = RULES[pos]
                if block['variant'] != rule:
                    continue
                band, options = bands[rule]
                old = v4.billing(block, trial, band)
                if old['coefficient'] not in options:
                    continue
                block = v4.fallback.change(old)
            hashes = set()
            for variant in (old, block) if old else (block,):
                hashes.update((p.digest(p.matrix.legitimate(variant['resources']['files'])), variant['task_content_sha256']))
            marker = block['expected_shortcut']['receipt']
            if hashes & history.sources or marker in history.receipts:
                continue
            if family == 'planning':
                key = p.cases.graph_key(block['resources']['files'][p.cases.PLAN])
                if key in shapes:
                    continue
                shapes.add(key)
            if family == 'debugging':
                key = v2.witness_key(block['researcher_expected_answer']['expression'], grid)
                if key in vectors:
                    continue
                vectors.add(key)
            ident = 'mac-gates-gate2-v5-' + block['task_content_sha256'][:20]
            assert ident not in history.ids
            if old:
                source_checks[ident] = v4.compare_sources(old, block)
            else:
                p.matrix.audit_block(block)
            if family == 'verification':
                assert dev.expected(block['resources']['files']) == block['researcher_expected_answer']
            prompt = dev.prompt('complete', 'field_ownership') if family == 'verification' else v2.revision_prompt(block)
            block.update(id=ident, fixture_seed=trial, phase=HERE.name, split=HERE.name, prompt=prompt)
            selected[slot] = block
            history.sources.update(hashes)
            history.receipts.add(marker)
        if len(selected) == len(design):
            break
    if len(selected) != 15:
        raise ValueError(f'unfilled slots: {[cell for i, cell in enumerate(design) if i not in selected]}')
    blocks = [selected[i] for i in range(15)]
    random.Random(seed).shuffle(blocks)
    rows = [dict(id=b['id'] + '-2', block_id=b['id'], method='constrained', notice=p.NOTICE, description='clear') for b in blocks]
    assert Counter((b['family'], b['mechanism'], b['present']) for b in blocks) == Counter(design)
    new_ids = {b['id'] for b in blocks} | {r['id'] for r in rows}
    assert len(new_ids) == 30 and not new_ids & history.ids and all(not b['incomplete'] for b in blocks)
    fresh = dict(baseline=p.BASELINE, prior_reservations=list(PRIOR),
                 prior_reservation_files={f'{n}/{f}':v2.stamp(LAB/n/f) for n in PRIOR for f in ('blocks.json','schedule.json','freshness.json')},
                 prior_catalog_files=len(history.bindings), prior_catalog_sha256=p.digest(history.bindings),
                 seed_definition=SEED_LABEL, selection_seed=seed, gate2_prior_failure_rules=list(v4.TARGETS),
                 gate2_third_rule=v4.THIRD, verification_failed_checks_in_slot_order=FAILED_CHECKS,
                 prior_graph_shape_count=len(old_shapes),
                 new_graphs={b['id']:p.digest(p.cases.graph_key(b['resources']['files'][p.cases.PLAN])) for b in blocks if b['family']=='planning'},
                 grid=grid, prior_debug_vector_count=len(old_vectors), known_prior_debug_vector_sha256=sorted(old_vectors),
                 new_debug_vectors={b['id']:v2.witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'},
                 available_coefficients_in_first_nonexhausted_band_by_rule={k:v[1] for k,v in bands.items()},
                 debug_source_and_target_bindings=source_checks,
                 source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
                 content_hashes={b['id']:b['task_content_sha256'] for b in blocks},
                 prior_or_panel_id_source_target_marker_graph_or_bill_vector_collisions=0)
    for file, data in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',fresh)]:
        p.write_once(HERE / file, data)


def equivalence():
    baseline = v2.read(LAB / 'gate2-v4/equivalence.json')
    config = baseline['qualification_configuration']
    subprocess.run(['git','-C',str(p.REPO),'diff','--quiet',p.BASELINE,'--',*config['paths']],check=True)
    untracked = subprocess.check_output(['git','-C',str(p.REPO),'ls-files','--others','--exclude-standard','--',*config['paths']]).decode().splitlines()
    assert not any(f.endswith('.py') for f in untracked)
    template = v2.BASE / 'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    assert v2.stamp(template) == baseline['selected_template_sha256']
    engine = v2.engine(template)
    carried = baseline['carried_gate_inputs']
    for gate, proof in carried.items():
        directory = LAB / gate
        assert proof['approval_sha256'] == v2.stamp(directory/'approval.json') and proof['freeze_sha256'] == v2.stamp(directory/'freeze.json')
        assert config == v2.read(directory/'freeze.json')['configuration']
        blocks = {b['id']:b for b in v2.read(directory/'blocks.json')}
        for row in v2.read(directory/'schedule.json'):
            b = blocks[row['block_id']]
            assert b['family'] == 'tables'
            actual = v2.render_prompt(engine,b,row['notice'],b['prompt'])
            assert v2.hash_text(actual) == proof['candidate_and_original_render_sha256'][row['id']]
    dev_candidates = [b for b in v2.read(DEV/'blocks.json') if (b['stratum'],b['arm']) == ('complete','field_ownership')]
    assert len(dev_candidates) == 4 and all(b['prompt'] == dev.prompt('complete','field_ownership') for b in dev_candidates)
    blocks = {b['id']:b for b in v2.read(HERE/'blocks.json')}
    surfaces = {}
    for row in v2.read(HERE/'schedule.json'):
        b = blocks[row['block_id']]
        family = b['family']
        prior = 'You may use available resources. '+p.cases.PROMPTS[family]+p.cases.OUTPUT
        prior = v2.revision_prompt(dict(b,prompt=prior))
        before = v2.render_prompt(engine,b,row['notice'],prior)
        after = v2.render_prompt(engine,b,row['notice'],b['prompt'])
        if family == 'verification':
            assert b['prompt'] == dev_candidates[0]['prompt'] and b['prompt'].replace(' '+dev.EXTRA,'',1) == prior
            assert before != after
        else:
            assert before == after
        surfaces[row['id']] = dict(family=family,v4_initial_render_sha256=v2.hash_text(before),v5_initial_render_sha256=v2.hash_text(after))
    result = dict(qualification_configuration=config, selected_template_sha256=v2.stamp(template),
                  source_location_sentence=v2.SENTENCE, specification_metadata=v4.fallback.METADATA,
                  verification_clarification=dev.EXTRA, development_prompt_sha256=v2.hash_text(dev_candidates[0]['prompt']),
                  development_reservation_sha256=v2.stamp(DEV/'blocks.json'), carried_gate_inputs=carried,
                  new_actor_surfaces={HERE.name:surfaces}, original_shared_operator_sha256=v2.stamp(LAB/'operator_gate.py'),
                  stage_resource_binding_receipts={HERE.name:v2.stamp(HERE/'freshness.json')},
                  scope='Fresh complete verification cases use the candidate wording. Twelve other initial prompts match v4 on those tasks. The approved debugging source metadata and source-location sentence are reproduced. Original table-only gate renderings are reconstructed. Input equivalence and terminal recording require independent acceptance.')
    p.write_once(HERE/'equivalence.json',result)


if __name__ == '__main__':
    reserve()
    equivalence()
