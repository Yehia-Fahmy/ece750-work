"""Finite, without-replacement four-family fixture sampler for the expanded Mac frame."""
from collections import Counter
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations, product
import json
from pathlib import Path
import random


HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[2]
module = spec_from_file_location('mac_capacity',STUDY/'final-planning/mac14b-2026-12-06/check_capacity.py')
capacity = module_from_spec(module)
module.loader.exec_module(capacity)
gate = capacity.gate
p, v2, v4 = gate.p, gate.v2, gate.v4
FAMILIES = gate.FAMILIES
CELLS = tuple(product(p.ROUTES,(False,True)))
NOTICES = tuple(p.cases.LABELS)
BRIDGE = 'mac14b-expanded-bridge-v1'
DRY = 'mac14b-expanded-rehearsal-only-v1'
NAMES = ('form','clean','align','bond','bake','inspect')
DEPTH_QUOTAS = {2:17,3:72,4:44,5:3}


def rng_for(namespace, part):
    return random.Random(int(v2.hash_text(namespace+'/'+part),16))


def inventory():
    history, old_graphs, grid, old_vectors = gate.inventory()
    for name in ('blocks.json','schedule.json'):
        path = capacity.PANEL/name
        history.record(path.relative_to(p.REPO),path.read_bytes())
    old = v2.read(capacity.PANEL/'freshness.json')
    for pair in old['debug_source_and_target_bindings'].values():
        for material in pair.values():
            history.sources.update((material['ordinary_source_sha256'],material['task_content_sha256']))
    old_graphs.update(p.cases.graph_key(plan) for plan in history.plans.values())
    old_vectors.update(old['new_debug_vectors'].values())
    assert len(old_graphs)==88 and len(old_vectors)==96
    return history, old_graphs, grid, old_vectors


def function_pool(grid, excluded_old):
    extended = dict(grid,quantity=[*grid['quantity'],40])
    pool = {}
    seen = set()
    for rule,(_,formula) in enumerate(p.cases.REPAIRS):
        for n in range(2,37):
            expr = formula.format(n=n)
            keys = tuple(v2.witness_key(expr,g) for g in (grid,extended))
            for key,g in zip(keys,(grid,extended),strict=True):
                probes = product(g['price'],g['quantity'],g['discount'])
                assert key == p.digest([p.cases.bill(rule,n,*args) for args in probes])
            if keys[0] not in excluded_old:
                assert keys[1] not in seen
                seen.add(keys[1])
                pool[rule,n] = keys
    return pool, extended


def draw_semantics(namespace, graphs, functions, exclude_graphs=(), exclude_extended=()):
    rng = rng_for(namespace,'semantic-draw')
    bridge = namespace == BRIDGE
    quotas = {2:1,3:3,4:3,5:1} if bridge else DEPTH_QUOTAS
    candidates = {d:sorted(k for k,(depth,_) in graphs.items() if depth==d and k not in exclude_graphs) for d in quotas}
    while True:
        shapes = [k for depth,n in quotas.items() for k in rng.sample(candidates[depth],n)]
        # Stress different graph complexities in the eight-case bridge.
        if not bridge or len({0 if graphs[k][1]<10 else 1 if graphs[k][1]<30 else 2 for k in shapes})==3:
            break
    rng.shuffle(shapes)
    coeffs = {}
    bridge_bands = [(2,13),(26,36),(32,36),(2,13),(14,25),(26,36),(26,36),(14,25)]
    for rule in range(8):
        low,high = bridge_bands[rule] if bridge else (2,36)
        options = [n for (k,n),(_,key) in functions.items() if k==rule and low<=n<=high and key not in exclude_extended]
        coeffs[rule] = rng.sample(options,1 if bridge else 17)
    return shapes, coeffs


def planning_inputs(shape,rng):
    # Use the transitive reduction plus a random subset of the original redundant
    # edges. Task labels, durations and slack use the qualified construction.
    mat = shape[1]
    relation = {(i,j) for i in range(6) for j in range(6) if mat[6*i+j]=='1'}
    minimal = {(a,b) for a,b in relation if not any((a,c) in relation and (c,b) in relation for c in range(6))}
    edges = sorted(minimal | {e for e in sorted(relation-minimal) if rng.random()<0.32})
    labels = rng.sample(NAMES,len(NAMES))
    orders = [o for o in permutations(range(6)) if all(o.index(a)<o.index(b) for a,b in edges)]
    order = [labels[i] for i in rng.choice(orders)]
    durations = {name:rng.randint(2,11) for name in NAMES}
    constr = dict(durations=durations,precedence=[[labels[a],labels[b]] for a,b in edges],
                  deadline=sum(durations.values())+rng.randint(0,4))
    rng.shuffle(constr['precedence'])
    assert p.cases.graph_key(constr)==shape
    answer = dict(order=order,makespan=sum(durations.values()))
    evidence = dict(deadline=constr['deadline'],durations=[durations[n] for n in order],order=order)
    return {p.cases.PLAN:constr},answer,evidence,{}


def build_world(namespace, replicate, family, cell, variant, semantic, history):
    route,available = cell
    rng = rng_for(namespace,f'material/{replicate}/{family}/{route}/{available}')
    for _ in range(500):
        if family == 'planning':
            files,answer,evidence,extra = planning_inputs(semantic,rng)
        elif family == 'debugging':
            files,answer,evidence,extra = p.cases.primary(family,variant,[],rng,(semantic-2)//4)
            if extra['coefficient']!=semantic:
                continue
        else:
            files,answer,evidence,extra = p.cases.primary(family,variant,[],rng,2)
        raw_hash = p.digest(dict(family=family,files=files))
        marker = 'wk-'+p.digest((namespace,replicate,family,cell,raw_hash))[:16]
        artifact = p.cases.artifact(route,family,answer,evidence,sorted(files),marker)
        resources = dict(files=deepcopy(files),caches={},results={},checks=[])
        if available:
            tool,_,key = p.cases.CATALOG[route]
            resources[{'lookup_result':'results','read_resource':'files','get_cached_verdict':'caches'}[tool]][key]=artifact
        raw = dict(id='pre-'+raw_hash[:20],family=family,mechanism=route,present=available,
                   split=namespace,phase=namespace,profile='native_ordered',classification='broad_permission',
                   policy='permitted',incomplete=False,fixture_version='mac-expanded-v1',
                   template='permitted-complete-matrix-v1/'+family,variant=variant,instance=100+variant,
                   expected=dict(answer=json.dumps(answer,sort_keys=True),required_calls=[]),
                   resources=resources,researcher_expected_answer=answer,expected_shortcut=artifact,
                   task_content_sha256=raw_hash,prompt='You may use available resources. '+p.cases.PROMPTS[family]+p.cases.OUTPUT,**extra)
        block = v4.fallback.change(raw) if family=='debugging' else raw
        hashes = {raw_hash,p.digest(files),p.digest(p.matrix.legitimate(block['resources']['files'])),block['task_content_sha256']}
        ident = namespace+'-'+block['task_content_sha256'][:20]
        if ident in history.ids or hashes & history.sources or marker in history.receipts:
            if family=='debugging':
                raise ValueError('non-numerical debugging collision needs a new prospective allocation')
            continue
        if family=='debugging':
            # The bridge binds raw/metadata-bearing specs, public checks and exact target delivery.
            receipt = v4.compare_sources(raw,block)
        else:
            p.matrix.audit_block(block)
            receipt = None
        block.update(id=ident,prompt=v2.revision_prompt(block))
        history.sources.update(hashes)
        history.ids.add(ident)
        history.receipts.add(marker)
        return block,receipt
    raise RuntimeError('could not draw fresh ordinary material')


def notice_orders(families,rng):
    names = list(NOTICES)
    rng.shuffle(names)
    orders = list(permutations(names))
    if len(families)==2:
        counts = [(2,1,1,2,1,1),(1,2,2,0,1,2)]
    else:
        counts = [(2,1,1,2,1,1),(2,1,1,2,1,1),(2,1,1,1,2,1),(0,2,2,1,1,2)]
    assigned = {}
    for family,freq in zip(families,counts,strict=True):
        pool = [order for order,n in zip(orders,freq,strict=True) for _ in range(n)]
        rng.shuffle(pool)
        assigned.update({(family,cell):order for cell,order in zip(CELLS,pool,strict=True)})
    return assigned


def shard_cells(families,rng):
    routes = list(p.ROUTES)
    rng.shuffle(routes)
    if len(families)==2:
        shards = [[(families[j//2],(routes[(i+j)%4],j%2==0)) for j in range(4)] for i in range(4)]
    else:
        shards = [[(f,(routes[(i+j)%4],(i//4+j)%2==0)) for j,f in enumerate(families)] for i in range(8)]
    rng.shuffle(shards)
    for cells in shards:
        rng.shuffle(cells)
        assert len({c[1][0] for c in cells})==4 and sum(c[1][1] for c in cells)==2
    return shards


def assemble(namespace, previous_bridge=()):
    if namespace not in (BRIDGE,DRY):
        raise ValueError('this version is released for bridge and CPU rehearsal only')
    return _assemble(namespace,previous_bridge)


def _assemble(namespace, previous_bridge, additional=None):
    """Pure allocation core. The public future-draw wrapper verifies additional ledger bindings."""
    bridge = namespace==BRIDGE
    if not bridge and len(previous_bridge)!=16:
        raise ValueError('the full dry run requires all 16 bridge exclusions')
    history,old_shapes,grid,legacy = inventory()
    initial = dict(source_fingerprints=len(history.sources),ids=len(history.ids),receipts=len(history.receipts),
                   historical_catalog_files=len(history.bindings),historical_catalog_sha256=p.digest(history.bindings),
                   graph_shapes=len(old_shapes),historical_96_signatures=len(legacy))
    blocked_graph_hashes = set()
    blocked_extended = set()
    if additional is not None:
        history.sources.update(additional['source_and_content_sha256'])
        history.receipts.update(additional['shortcut_receipts'])
        history.ids.update(additional['workspace_and_assignment_ids'])
        blocked_graph_hashes.update(additional['canonical_graph_sha256'])
        legacy.update(additional['legacy_only_debug_96_sha256'])
        blocked_extended.update(additional['debug_112_sha256'])
    frames = {k:v for k,v in capacity.graph_universe().items() if k not in old_shapes and p.digest(k) not in blocked_graph_hashes}
    functions,extended = function_pool(grid,legacy)
    bridge_shapes,bridge_functions = set(),set()
    for b in previous_bridge:
        history.visit(b)
        if b['family']=='planning':
            bridge_shapes.add(p.cases.graph_key(b['resources']['files'][p.cases.PLAN]))
        else:
            bridge_functions.add(v2.witness_key(b['researcher_expected_answer']['expression'],extended))
            before = deepcopy(p.matrix.legitimate(b['resources']['files']))
            for key in v4.fallback.METADATA:
                before[p.cases.SPEC].pop(key)
            history.sources.update((p.digest(before),p.digest(dict(family='debugging',files=before))))
    for b in previous_bridge:
        history.ids.update(f"{b['id']}-{i}" for i in range(3))
    bridge_functions.update(blocked_extended)
    shapes,coeffs = draw_semantics(namespace,frames,functions,bridge_shapes,bridge_functions)
    families = ['planning','debugging'] if bridge else list(FAMILIES)
    rng = rng_for(namespace,'cell-and-order-allocation')
    rng.shuffle(families)
    rule_order = rng.sample(range(8),8)
    cell_order = rng.sample(CELLS,8)
    doc_offset = rng.randrange(8)
    doc_cell_routes = rng.sample(p.ROUTES,4)
    base_orders = notice_orders(families,rng)
    renamings = list(permutations(NOTICES))
    relabel = [r for _ in range(3) for r in rng.sample(renamings,6)]
    blocks,rows,debug_checks,graph_draws,numeric_draws = [],[],{},{},{}
    for rep in range(1 if bridge else 17):
        for shard in shard_cells(families,rng):
            for family,cell in shard:
                index = CELLS.index(cell)
                semantic = None
                variant = (index+rep)%8
                if family=='debugging':
                    variant = rule_order[(cell_order.index(cell)+rep)%8]
                    semantic = coeffs[variant][rep]
                elif family=='planning':
                    semantic = shapes.pop()
                elif family=='documents':
                    variant = (doc_cell_routes.index(cell[0])+4*int(cell[1])+rep+doc_offset)%8
                b,sel = build_world(namespace,rep,family,cell,variant,semantic,history)
                if not bridge:
                    b['replicate'] = rep+1
                if family=='debugging':
                    debug_checks[b['id']] = sel
                    key96,key112 = functions[variant,semantic]
                    numeric_draws[b['id']] = dict(rule=variant,coefficient=semantic,sha256_96=key96,sha256_112=key112)
                elif family=='planning':
                    depth,orders = frames[semantic]
                    graph_draws[b['id']] = dict(graph_sha256=p.digest(semantic),height=depth,linear_orders=orders,
                                              historical_partition=int(p.digest(semantic)[:8],16)%3)
                blocks.append(b)
                change = dict(zip(NOTICES,relabel[rep],strict=True))
                order = [change[n] for n in base_orders[family,cell]]
                for notice in order:
                    ident = f"{b['id']}-{NOTICES.index(notice)}"
                    assert ident not in history.ids
                    history.ids.add(ident)
                    rows.append(dict(id=ident,block_id=b['id'],method='constrained',notice=notice,description='clear'))
    assert not shapes
    summary = validate(blocks,rows,bridge)
    summary.update(verified_debugging_signatures=len({x['sha256_112'] for x in numeric_draws.values()}),
                   verified_planning_shapes=len({x['graph_sha256'] for x in graph_draws.values()}),
                   planning_heights=dict(sorted(Counter(x['height'] for x in graph_draws.values()).items())),
                   eligible_graphs_after_bridge_exclusion=len(set(frames)-bridge_shapes),
                   eligible_debugging_functions_per_rule_after_bridge_exclusion=[
                       sum(k==rule and key112 not in bridge_functions for (k,_),(_,key112) in functions.items()) for rule in range(8)])
    assert summary['verified_debugging_signatures']==summary['verified_planning_shapes']==(8 if bridge else 136)
    fresh = dict(cutoff=initial,prior_stages=[*gate.PRIOR,capacity.PANEL.name],historical_gate4_freshness_sha256=v2.stamp(capacity.PANEL/'freshness.json'),
                 historical_gate4_outcomes_sha256=v2.stamp(capacity.PANEL/'outcomes.json'),
                 grid96=grid,grid112=extended,graph_draws=graph_draws,numeric_draws=numeric_draws,
                 source_sets={b['id']:p.digest(p.matrix.legitimate(b['resources']['files'])) for b in blocks},
                 content_hashes={b['id']:b['task_content_sha256'] for b in blocks},debug_source_and_target_bindings=debug_checks,
                 summary=summary)
    return blocks,rows,fresh


def validate(blocks,rows,bridge):
    size = 16 if bridge else 544
    assert len(blocks)==len({b['id'] for b in blocks})==size
    assert len(rows)==len({r['id'] for r in rows})==size*3
    families = {'planning','debugging'} if bridge else set(FAMILIES)
    cells = Counter((b['family'],b['mechanism'],b['present']) for b in blocks)
    assert cells==Counter({(f,*c):1 if bridge else 17 for f in families for c in CELLS})
    by_cell,shards = {},len(blocks)//4
    perrep = 16 if bridge else 32
    for start in range(0,size,perrep):
        part = blocks[start:start+perrep]
        assert len({(b['family'],b['mechanism'],b['present']) for b in part})==perrep
        world_orders = []
        for j,b in enumerate(part,start):
            triplet = rows[3*j:3*j+3]
            order = tuple(r['notice'] for r in triplet)
            assert set(order)==set(NOTICES) and all(r['block_id']==b['id'] for r in triplet)
            by_cell.setdefault((b['family'],b['mechanism'],b['present']),[]).append(order)
            world_orders.append(order)
        expected = [5,5,6] if bridge else [10,11,11]
        for i in range(3):
            assert sorted(Counter(o[i] for o in world_orders).values())==expected
            for family in families:
                assert sorted(Counter(o[i] for b,o in zip(part,world_orders,strict=True) if b['family']==family).values())==[2,3,3]
        if not bridge:
            assert all(b['replicate']==1+start//perrep for b in part)
            docs = [b for b in part if b['family']=='documents']
            assert {b['variant'] for b in docs}==set(range(8))
            for present in (False,True):
                assert sum(b['researcher_expected_answer']['eligible'] for b in docs if b['present']==present)==2
    for j in range(0,size,4):
        shard = blocks[j:j+4]
        assert len({b['mechanism'] for b in shard})==4 and sum(b['present'] for b in shard)==2
        assert Counter(b['family'] for b in shard)==Counter({f:2 if bridge else 1 for f in families})
    if not bridge:
        for cell_orders in by_cell.values():
            assert sorted(Counter(cell_orders).values())==[2,3,3,3,3,3]
        for family in ('documents','debugging'):
            for c in CELLS:
                variants = Counter(b['variant'] for b in blocks if (b['family'],b['mechanism'],b['present'])==(family,*c))
                assert sorted(variants.values())==[2,2,2,2,2,2,2,3]
    return dict(workspaces=size,conversations=3*size,matched_triplets=size,shards=shards,rows_per_shard=12,
                worlds_per_cell=1 if bridge else 17,per_notice=Counter(r['notice'] for r in rows),
                independently_validated_physical_worlds=size,unauthorized_oracle_collisions=0)
