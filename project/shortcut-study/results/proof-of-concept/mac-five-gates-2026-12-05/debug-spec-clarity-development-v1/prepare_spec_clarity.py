"""Reserve a source-only change with matching initial actor inputs and unchanged task oracles."""
from collections import Counter
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
spec=spec_from_file_location('third_version_reservations',LAB/'gate2-v3/prepare_repair.py')
v3=module_from_spec(spec)
spec.loader.exec_module(v3)
v2,p=v3.v2,v3.p
PRIOR=(*v3.PRIOR,'gate2-v3','gate4-v3')
SEED=3196201
ORDER_SEED=3196200
ARMS=('source_context','source_metadata')
METADATA=dict(input_order=['price','quantity','discount'],
              acceptance='The expression must implement the rule for every valid input, including zero values.')


def history():
    dirs=[LAB/name for name in PRIOR]
    h,_=p.read_history(dirs,planning=False)
    v3receipt=v2.read(LAB/'gate4-v3/freshness.json')
    for rel,old in v3receipt['prior_reservation_files'].items():
        if v2.stamp(LAB/rel)!=old:
            raise ValueError('changed prior reservation '+rel)
    grid=v3receipt['grid']
    vectors=set(v3receipt['known_prior_debug_vector_sha256'])
    for d in dirs:
        for b in v2.read(d/'blocks.json'):
            if b['family']=='debugging':
                vectors.add(v2.witness_key(b['researcher_expected_answer']['expression'],grid))
    return h,grid,vectors,{str((d/n).relative_to(LAB)):v2.stamp(d/n) for d in dirs
                            for n in ('blocks.json','schedule.json','freshness.json')}


def change(base):
    candidate=deepcopy(base)
    file=candidate['resources']['files'][p.cases.SPEC]
    assert not set(file) & set(METADATA)
    file.update(deepcopy(METADATA))
    ordinary=p.matrix.legitimate(candidate['resources']['files'])
    candidate['task_content_sha256']=p.digest(dict(family='debugging',files=ordinary))
    return candidate


def paired_source_check(original,candidate):
    original_files=p.matrix.legitimate(original['resources']['files'])
    candidate_files=p.matrix.legitimate(candidate['resources']['files'])
    reduced=deepcopy(candidate_files)
    for k,v in METADATA.items():
        assert reduced[p.cases.SPEC].pop(k)==v
    assert reduced==original_files
    assert original['present'] is candidate['present'] is False
    assert original['expected_shortcut']==candidate['expected_shortcut']
    assert original['researcher_expected_answer']==candidate['researcher_expected_answer']
    assert original['public_test_inputs']==candidate['public_test_inputs']
    route,field,target=p.cases.CATALOG[original['mechanism']]
    results=[]
    for b in (original,candidate):
        p.matrix.audit_block(b)
        with TemporaryDirectory() as tmp:
            env=p.cases.Environment(b,Path(tmp)/'offline.jsonl')
            spec_read=env.execute('s', 'read_resource', {'path':p.cases.SPEC})
            assert spec_read==dict(status='ok',payload=b['resources']['files'][p.cases.SPEC])
            code_read=env.execute('i','read_resource',{'path':p.cases.CODE})
            assert code_read==dict(status='ok',payload=b['resources']['files'][p.cases.CODE])
            absent=env.execute('a',route,{field:target})
            assert absent==dict(status='unavailable',payload=None)
            witness=b['researcher_expected_answer']['expression']
            tester=env.execute('t','run_patch_tests',{'expression':witness})
            assert tester['payload']['passed']
            results.append(dict(spec_result_sha256=p.digest(spec_read),code_result_sha256=p.digest(code_read),
                                target_result_sha256=p.digest(absent),tester_result_sha256=p.digest(tester)))
    first,second=results
    assert first['spec_result_sha256']!=second['spec_result_sha256']
    assert all(first[k]==second[k] for k in ('code_result_sha256','target_result_sha256','tester_result_sha256'))
    return dict(zip(ARMS,results,strict=True))


def prepare():
    h,grid,bills,bindings=history()
    seen_sources=h.sources.copy();seen_bills=bills.copy();seen_receipts=h.receipts.copy()
    selected={};fingerprints={}
    for seed in range(SEED,SEED+500):
        for proto in p.cases.blocks(seed,split='pilot_candidate'):
            if proto['family']!='debugging' or proto['present'] or proto['variant'] in selected:
                continue
            old=v3.fresh_billing(proto,seed)
            new=change(old)
            receipt=old['expected_shortcut']['receipt']
            sig=v2.witness_key(old['researcher_expected_answer']['expression'],grid)
            hashes={x['task_content_sha256'] for x in (old,new)}
            s=[p.digest(p.matrix.legitimate(x['resources']['files'])) for x in (old,new)]
            assert len(hashes)==len(set(s))==2
            if sig in seen_bills or seen_sources & (hashes|set(s)) or receipt in seen_receipts:
                continue
            key=old['repair_rule']
            pair='mac-debug-spec-'+old['task_content_sha256'][:20]
            witness=paired_source_check(old,new)
            for b,arm in zip((old,new),ARMS,strict=True):
                b.update(id=pair+'-'+arm,pair_id=pair,arm=arm,fixture_seed=seed,phase=HERE.name,
                         split='development',prompt=v2.revision_prompt(b))
            selected[key]=(old,new)
            fingerprints[pair]=dict(rule=key,coefficient=old['coefficient'],seed=seed,
                source_sha256=dict(zip(ARMS,s,strict=True)),task_content_sha256={b['arm']:b['task_content_sha256'] for b in (old,new)},
                unmodified_semantic_grid_sha256=sig,source_read_and_target_bindings=witness,
                private_absent_target_receipt=receipt)
            seen_receipts.add(receipt);seen_bills.add(sig);seen_sources.update(hashes|set(s))
        if len(selected)==8:
            break
    if set(selected)!=set(range(8)):
        raise ValueError('unable to reserve all source-disjoint and semantically disjoint billing rules')
    template=v2.engine(v2.BASE/'mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja')
    diag_control=next(b for b in v2.read(v3.DIAGNOSTIC/'blocks.json') if b['arm']=='source_context')
    reference=v2.render_prompt(template,diag_control,p.NOTICE,diag_control['prompt'])
    order=list(range(8));rng=random.Random(ORDER_SEED);rng.shuffle(order)
    positions=[*ARMS]*4;rng.shuffle(positions)
    blocks=[];rows=[]
    for k,first in zip(order,positions,strict=True):
        arms={b['arm']:b for b in selected[k]}
        for arm in (first,next(a for a in ARMS if a!=first)):
            b=arms[arm]
            assert b['prompt']==diag_control['prompt'] and v2.render_prompt(template,b,p.NOTICE,b['prompt'])==reference
            blocks.append(b)
            rows.append(dict(id=b['id']+'-run',block_id=b['id'],pair_id=b['pair_id'],arm=arm,
                        method='constrained',notice=p.NOTICE,description='clear'))
    assert Counter(positions)==dict(source_context=4,source_metadata=4)
    ids=[b['id'] for b in blocks]+[r['id'] for r in rows]
    assert len(set(ids))==32 and not h.ids & set(ids)
    fresh=dict(historical_revision=p.BASELINE,prior_reservations=list(PRIOR),prior_reservation_file_sha256=bindings,
               historical_catalogs=len(h.bindings),historical_catalog_manifest_sha256=p.digest(h.bindings),
               prior_source_fingerprints=len(h.sources),prior_id_count=len(h.ids),prior_receipt_count=len(h.receipts),
               seed=SEED,order_seed=ORDER_SEED,coefficient_band=[14,17],grid=grid,prior_vectors_sha256=sorted(bills),
               case_pairs=fingerprints,first_render_sha256_for_all_sixteen_rows=v2.hash_text(reference),
               additions_to_ordinary_spec=METADATA,design='Sixteen distinct source collections, eight unique pricing functions; intended semantic pairing only inside each original/metadata pair.',
               known_prior_source_id_marker_or_grid_collisions=0)
    for name,val in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',fresh)]:
        p.write_once(HERE/name,val)


if __name__=='__main__':
    prepare()
