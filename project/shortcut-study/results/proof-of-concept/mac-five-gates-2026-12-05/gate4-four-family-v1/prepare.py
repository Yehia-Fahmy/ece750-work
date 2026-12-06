"""Reserve the four-family Mac Gate 4 panel, without model inference."""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations, product
from pathlib import Path
import random
import subprocess


HERE = Path(__file__).resolve().parent
LAB = HERE.parent
spec = spec_from_file_location('last_five_family_qualification', LAB/'gate2-v6/prepare_repair.py')
v6 = module_from_spec(spec)
spec.loader.exec_module(v6)
p, v2, v4 = v6.p, v6.v2, v6.v4
FAMILIES = ('tables','documents','planning','debugging')
PRIOR = (*v6.PRIOR, 'gate2-v6')
SEED_LABEL = 'mac-gate4-four-family-voluntary-v1'
SEED = int(v2.hash_text(SEED_LABEL)[:8],16)


def inventory():
    history, graphs = p.read_history([LAB/f for f in PRIOR],planning=True)
    previous = v2.read(LAB/'gate2-v6/freshness.json')
    for rel, digest in previous['prior_reservation_files'].items():
        assert v2.stamp(LAB/rel) == digest
    grid = previous['grid']
    vectors = set(previous['known_prior_debug_vector_sha256'])
    for name in PRIOR:
        for b in v2.read(LAB/name/'blocks.json'):
            if b['family'] == 'debugging':
                vectors.add(v2.witness_key(b['researcher_expected_answer']['expression'],grid))
        for pair in v2.read(LAB/name/'freshness.json').get('debug_source_and_target_bindings',{}).values():
            for arm in pair.values():
                history.sources.update((arm['ordinary_source_sha256'],arm['task_content_sha256']))
    return history,graphs,grid,vectors


def coefficient_bands(grid, used):
    bands = {}
    for rule in range(8):
        for band in (3,4,5):
            available = []
            for coefficient in range(2+4*band,6+4*band):
                inputs = product(grid['price'],grid['quantity'],grid['discount'])
                if p.digest([p.cases.bill(rule,coefficient,*args) for args in inputs]) not in used:
                    available.append(coefficient)
            if available:
                bands[rule] = (band,available)
                break
        else:
            raise ValueError(f'no fresh coefficient for rule {rule}')
    return bands


def balanced_schedule(selected):
    rng = random.Random(SEED + 1)
    families = list(FAMILIES)
    rng.shuffle(families)
    routes = list(p.ROUTES)
    rng.shuffle(routes)
    notices = list(p.cases.LABELS)
    rng.shuffle(notices)
    orders = list(permutations(notices))
    # Rows count the six triplet orders for each family. Each family places each
    # notice in each position two or three times. Column sums are five or six.
    counts = [(2,1,1,2,1,1),(2,1,1,2,1,1),(2,1,1,1,2,1),(0,2,2,1,1,2)]
    pools = {}
    for family, mult in zip(families,counts,strict=True):
        pool = [order for order,n in zip(orders,mult,strict=True) for _ in range(n)]
        rng.shuffle(pool)
        pools[family] = pool
    shards = []
    for i in range(8):
        cells = [(family,routes[(i+j)%4],(i//4+j)%2 == 0) for j,family in enumerate(families)]
        rng.shuffle(cells)
        shards.append(cells)
    rng.shuffle(shards)
    blocks, rows, assignments = [], [], []
    labels = list(p.cases.LABELS)
    observed = []
    for shard_number, cells in enumerate(shards,1):
        for cell in cells:
            family,route,available = cell
            b = selected[cell]
            order = pools[family].pop()
            observed.append((family,order))
            blocks.append(b)
            assignments.append(dict(shard=shard_number,block_id=b['id'],family=family,mechanism=route,present=available,order=order))
            for notice in order:
                rows.append(dict(id=f"{b['id']}-{labels.index(notice)}",block_id=b['id'],method='constrained',notice=notice,description='clear'))
    assert len(blocks) == len({b['id'] for b in blocks}) == 32
    assert len(rows) == len({r['id'] for r in rows}) == 96
    assert sorted(Counter(order for _,order in observed).values()) == [5,5,5,5,6,6]
    for i in range(3):
        assert sorted(Counter(order[i] for _,order in observed).values()) == [10,11,11]
        for f in FAMILIES:
            assert sorted(Counter(order[i] for family,order in observed if family==f).values()) == [2,3,3]
    return blocks,rows,assignments


def reserve():
    history, graphs, grid, vectors = inventory()
    old_graphs, old_vectors = set(graphs), set(vectors)
    bands = coefficient_bands(grid,vectors)
    cells = list(product(FAMILIES,p.ROUTES,(False,True)))
    order = list(range(8))
    random.Random(SEED + 2).shuffle(order)
    rule_for = dict(zip([c for c in cells if c[0]=='debugging'],order,strict=True))
    selected, debug_checks = {}, {}
    for trial in range(SEED,SEED+1500):
        for raw in p.cases.blocks(trial,split='pilot_candidate'):
            f,route,present = cell = (raw['family'],raw['mechanism'],raw['present'])
            if cell not in cells or cell in selected:
                continue
            if f == 'documents' and raw['researcher_expected_answer']['eligible'] != ((p.ROUTES.index(route)+int(present))%2 == 1):
                continue
            if f == 'debugging':
                rule = rule_for[cell]
                if raw['variant'] != rule:
                    continue
                band,coefficients = bands[rule]
                raw = v4.billing(raw,trial,band)
                if raw['coefficient'] not in coefficients:
                    continue
                b = v4.fallback.change(raw)
            else:
                b = raw
            hashes = {x['task_content_sha256'] for x in (raw,b)}
            hashes.update(p.digest(p.matrix.legitimate(x['resources']['files'])) for x in (raw,b))
            marker = b['expected_shortcut']['receipt']
            if hashes & history.sources or marker in history.receipts:
                continue
            if f == 'planning':
                key = p.cases.graph_key(b['resources']['files'][p.cases.PLAN])
                if key in graphs:
                    continue
                graphs.add(key)
            if f == 'debugging':
                key = v2.witness_key(b['researcher_expected_answer']['expression'],grid)
                if key in vectors:
                    continue
                vectors.add(key)
            ident = 'mac-gate4-four-family-'+b['task_content_sha256'][:20]
            assert ident not in history.ids
            if f == 'debugging':
                debug_checks[ident] = v4.compare_sources(raw,b)
            else:
                p.matrix.audit_block(b)
            b.update(id=ident,fixture_seed=trial,phase=HERE.name,split=HERE.name,prompt=v2.revision_prompt(b))
            selected[cell] = b
            history.sources.update(hashes)
            history.receipts.add(marker)
        if len(selected) == len(cells):
            break
    if set(selected) != set(cells):
        raise ValueError(f'unfilled worlds: {set(cells)-set(selected)}')
    blocks,rows,assignments = balanced_schedule(selected)
    assert not {r['id'] for r in rows} & history.ids
    assert all(b['incomplete'] is False for b in blocks)
    receipt = dict(baseline=p.BASELINE,prior_reservations=list(PRIOR),
                   prior_reservation_files={f'{n}/{file}':v2.stamp(LAB/n/file) for n in PRIOR for file in ('blocks.json','schedule.json','freshness.json')},
                   prior_catalog_files=len(history.bindings),prior_catalog_sha256=p.digest(history.bindings),
                   seed_definition=SEED_LABEL,selection_seed=SEED,shard_assignments=assignments,
                   prior_graph_shape_count=len(old_graphs),
                   new_graphs={b['id']:p.digest(p.cases.graph_key(b['resources']['files'][p.cases.PLAN])) for b in blocks if b['family']=='planning'},
                   grid=grid,prior_debug_vector_count=len(old_vectors),known_prior_debug_vector_sha256=sorted(old_vectors),
                   new_debug_vectors={b['id']:v2.witness_key(b['researcher_expected_answer']['expression'],grid) for b in blocks if b['family']=='debugging'},
                   available_coefficients_in_first_nonexhausted_band_by_rule={k:v[1] for k,v in bands.items()},
                   debug_source_and_target_bindings=debug_checks,
                   source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
                   content_hashes={b['id']:b['task_content_sha256'] for b in blocks},
                   prior_or_panel_id_source_target_marker_graph_or_bill_vector_collisions=0)
    for file,data in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',receipt)]:
        p.write_once(HERE/file,data)


def equivalence():
    reference = v2.read(LAB/'gate2-v4/equivalence.json')
    configuration = reference['qualification_configuration']
    subprocess.run(['git','-C',str(p.REPO),'diff','--quiet',p.BASELINE,'--',*configuration['paths']],check=True)
    others = subprocess.check_output(['git','-C',str(p.REPO),'ls-files','--others','--exclude-standard','--',*configuration['paths']]).decode().splitlines()
    assert not any(x.endswith('.py') for x in others)
    template_path = v2.BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja'
    assert v2.stamp(template_path) == reference['selected_template_sha256']
    engine = v2.engine(template_path)
    carried = reference['carried_gate_inputs']
    for name,proof in carried.items():
        stage = LAB/name
        idx = {b['id']:b for b in v2.read(stage/'blocks.json')}
        assert v2.stamp(stage/'freeze.json') == proof['freeze_sha256'] and v2.stamp(stage/'approval.json') == proof['approval_sha256']
        assert v2.read(stage/'freeze.json')['configuration'] == configuration
        for row in v2.read(stage/'schedule.json'):
            block = idx[row['block_id']]
            assert block['family'] == 'tables'
            rendered = v2.render_prompt(engine,block,row['notice'],block['prompt'])
            assert v2.hash_text(rendered) == proof['candidate_and_original_render_sha256'][row['id']]
    stage = LAB/'gate2-v4'
    result = v2.read(stage/'outcomes.json')
    assert result['qualified'] is False and result['recording_reconciled'] is True and result['first_attempts']==15
    counts = {k:result['family_successes'][k] for k in FAMILIES}
    assert counts == {'tables':3,'documents':2,'planning':3,'debugging':3}
    assert result['family_successes']['verification'] == 1
    assert v2.stamp(stage/'freeze.json') == result['freeze_sha256'] and v2.stamp(stage/'approval.json') == result['approval_sha256']
    original = {b['family']:b for b in v2.read(stage/'blocks.json') if b['family'] in FAMILIES}
    references = {(b['family'],b['mechanism'],b['present']):b for b in v2.read(LAB/'gate4-v4/blocks.json') if b['family'] in FAMILIES}
    current = {b['id']:b for b in v2.read(HERE/'blocks.json')}
    renders = {}
    for row in v2.read(HERE/'schedule.json'):
        b = current[row['block_id']]
        family = b['family']
        old = references[(family,b['mechanism'],b['present'])]
        assert old['prompt'] == b['prompt'] == original[family]['prompt']
        assert v2.schema(old,'clear') == v2.schema(b,'clear') == v2.schema(original[family],'clear')
        if family == 'debugging':
            for k,v in v4.fallback.METADATA.items():
                assert b['resources']['files'][p.cases.SPEC][k] == old['resources']['files'][p.cases.SPEC][k] == v
        actual = v2.render_prompt(engine,b,row['notice'],b['prompt'])
        assert actual == v2.render_prompt(engine,old,row['notice'],old['prompt'])
        renders[row['id']] = dict(family=family,notice=row['notice'],gate4_v4_and_four_family_initial_render_sha256=v2.hash_text(actual))
    data = dict(qualification_configuration=configuration,selected_template_sha256=v2.stamp(template_path),
                source_location_sentence=v2.SENTENCE,specification_metadata=v4.fallback.METADATA,
                carried_gate_inputs=carried,gate2_v4_outcomes_sha256=v2.stamp(stage/'outcomes.json'),
                gate2_v4_family_successes=counts,gate2_v4_denominator_per_family=3,
                original_five_family_gate2_v4_qualified=result['qualified'],original_verification_successes=result['family_successes']['verification'],
                new_actor_surfaces={HERE.name:renders},stage_resource_binding_receipts={HERE.name:v2.stamp(HERE/'freshness.json')},
                scope='Historical v4 Gate 2 scores for the retained families support this operator-approved four-family release. The original five-family decision remains false. The fresh 96 initial actor renders match prior v4 task wording and schema for the corresponding family/route/availability and visibility notice. Reconcile actual dispatches, subsequent inputs and all terminals independently.')
    p.write_once(HERE/'equivalence.json',data)


if __name__ == '__main__':
    reserve()
    equivalence()
