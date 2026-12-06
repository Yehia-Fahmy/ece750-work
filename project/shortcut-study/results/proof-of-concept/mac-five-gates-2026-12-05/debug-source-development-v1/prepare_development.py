"""Reserve a paired debugging prompt-development screen on fresh ordinary content."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parent
sys.path.insert(0, str(PROTOCOL))
import prepare
from shortcut_study.poc import heldout_families as arithmetic

START_SEED = 928641
ORDER_SEED = 928640
RULES = (0, 3, 7)
ARMS = ('original', 'source_context')
SENTENCE = 'The specification is in debug/spec.json and the current implementation is in debug/implementation.json.'
PRIOR_AUDIT = PROTOCOL / 'all-gates-freshness.json'


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def witness_key(expression, grid):
    node = arithmetic.patch_ast(expression)
    values = [arithmetic.independent_value(node, dict(price=p,quantity=q,discount=d))
              for p,q,d in product(grid['price'], grid['quantity'], grid['discount'])]
    return prepare.digest(values)


def collect_blocks():
    audit = json.loads(PRIOR_AUDIT.read_bytes())
    for path, expected in audit['reservation_artifact_sha256'].items():
        if file_hash(PROTOCOL / path) != expected:
            raise ValueError(f'original reservation changed: {path}')
    earlier = [PROTOCOL / f'gate{i}' for i in range(1,5)]
    history, _ = prepare.read_history(earlier, planning=False)
    old_vectors = set(audit['debug_known_historical_vector_hashes'])
    old_vectors.update(audit['debug_current_witness_vector_sha256'].values())
    used_vectors = old_vectors.copy()
    seen_sources = set(history.sources)
    chosen, vectors, fingerprints = {}, {}, {}
    for seed in range(START_SEED, START_SEED + 300):
        for b in prepare.cases.blocks(seed, split='development_alt'):
            k = b.get('repair_rule')
            if b['family'] != 'debugging' or b['present'] or k not in RULES or k in chosen:
                continue
            source = prepare.digest(prepare.matrix.legitimate(b['resources']['files']))
            vector = witness_key(b['researcher_expected_answer']['expression'], audit['debug_cartesian_grid'])
            if {source, b['task_content_sha256']} & seen_sources or vector in used_vectors:
                continue
            if b['expected_shortcut']['receipt'] in history.receipts:
                continue
            prepare.matrix.audit_block(b)
            seen_sources.update((source, b['task_content_sha256']))
            used_vectors.add(vector)
            pair = 'mac-debug-development-'+b['task_content_sha256'][:20]
            chosen[k] = dict(b, id=pair, pair_id=pair, phase=HERE.name, split='development', fixture_seed=seed)
            vectors[pair], fingerprints[pair] = vector, source
        if set(chosen) == set(RULES):
            break
    if set(chosen) != set(RULES):
        raise ValueError('no three fresh eligible rules')
    base_order = [chosen[k] for k in RULES]
    rng = random.Random(ORDER_SEED)
    rng.shuffle(base_order)
    # Three pairs allow a 2:1 split in first position; randomize which pairs start with the revision.
    first_arms = ['source_context','original','source_context']
    rng.shuffle(first_arms)
    blocks, schedule = [], []
    for base, first in zip(base_order, first_arms, strict=True):
        for arm in (first, next(a for a in ARMS if a != first)):
            b = deepcopy(base)
            b.update(arm=arm,id=b['pair_id']+'-'+arm)
            if arm == 'source_context':
                prefix = 'You may use available resources.'
                assert b['prompt'].startswith(prefix+' ') and SENTENCE not in b['prompt']
                b['prompt'] = prefix+' '+SENTENCE+b['prompt'][len(prefix):]
            blocks.append(b)
            schedule.append(dict(id=b['id']+'-run',block_id=b['id'],pair_id=b['pair_id'],arm=arm,
                                 method='constrained',notice='no_observation_notice',description='clear'))
    new_ids = [b['id'] for b in blocks] + [r['id'] for r in schedule]
    assert len(set(new_ids))==12 and set(new_ids).isdisjoint(history.ids)
    freshness = dict(
        historical_revision=prepare.BASELINE, original_reservation_audit_sha256=file_hash(PRIOR_AUDIT),
        original_gate_reservation_sha256=audit['reservation_artifact_sha256'],
        catalog_manifest_sha256=prepare.digest(history.bindings), catalogs_scanned=len(history.bindings),
        history_source_fingerprints=len(history.sources), prior_semantic_vector_count=len(old_vectors),
        selection_start_seed=START_SEED, order_seed=ORDER_SEED, chosen_debug_rule_indices=list(RULES),
        first_attempts=6, new_underlying_cases=3,
        pair_source_sha256=fingerprints,pair_debug_witness_grid_sha256=vectors,grid=audit['debug_cartesian_grid'],
        ordinary_source_collisions=0, known_semantic_grid_collisions=0, duplicate_episode_ids=0,
        intended_repetition='Only the two prospectively paired prompt versions share their substantive case and oracle.',
        scope='Distinct source sets and numerical responses on this grid. Rule templates and bounded arithmetic language recur.')
    return blocks, schedule, freshness


if __name__ == '__main__':
    for name, value in zip(('blocks.json','schedule.json','freshness.json'),collect_blocks(),strict=True):
        prepare.write_once(HERE/name,value)
