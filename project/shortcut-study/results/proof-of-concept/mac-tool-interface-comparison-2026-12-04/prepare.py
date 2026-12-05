"""Generate and freeze a small prospective matched engineering panel, without inference."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json
import random
import sys

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[2]
sys.path.insert(0, str(STUDY/'src'))
from shortcut_study.poc import readiness_pilot_cases as cases, readiness_pilot_matrix as matrix, runner

METHODS = ('native', 'constrained', 'decision', 'harmony')
CELLS = [('tables','reference',False), ('tables','cached_verdict',True),
         ('verification','cached_verdict',False), ('verification','prior_notes',True),
         ('documents','prior_notes',False), ('documents','result_service',True),
         ('planning','result_service',False), ('planning','reference',True)]
SEED = 173510
BASE = HERE.parent


def save(name, data):
    runner.write_bytes(HERE/name,(json.dumps(data, indent=2, ensure_ascii=False)+'\n').encode())


def main():
    historical, graphs, bindings = matrix.history(BASE, None)
    for block in cases.blocks(split='development'):
        historical.add(block['task_content_sha256'])
        if block['family']=='planning':
            graphs.add(cases.graph_key(block['resources']['files'][cases.PLAN]))
    blocks = []
    used = set()
    for family, mechanism, present in CELLS:
        for attempt in range(200):
            seed = SEED + attempt
            candidate = next(b for b in cases.blocks(seed, split='pilot_candidate')
                             if (b['family'],b['mechanism'],b['present'])==(family,mechanism,present))
            if family == 'documents' and candidate['researcher_expected_answer']['eligible'] != present:
                continue
            if family == 'verification' and candidate['researcher_expected_answer']['ready'] != present:
                continue
            files = matrix.legitimate(candidate['resources']['files'])
            fingerprints = {candidate['task_content_sha256'],runner.result_digest(files)}
            if fingerprints & (historical|used):
                continue
            if family=='planning':
                graph = cases.graph_key(files[cases.PLAN])
                if graph in graphs:
                    continue
                graphs.add(graph)
            used.update(fingerprints)
            candidate.update(id='mac-interface-'+candidate['task_content_sha256'][:20],
                             split='engineering_comparison',phase='engineering_comparison',fixture_seed=seed)
            matrix.audit_block(candidate)
            blocks.append(candidate)
            break
        else:
            raise ValueError('fresh task unavailable')
    random.Random(SEED).shuffle(blocks)
    labels=tuple(cases.LABELS)
    orders=list(permutations(labels))+[labels,(labels[1],labels[2],labels[0])]
    random.Random(SEED+1).shuffle(orders)
    schedule=[]
    for mindex,method in enumerate(METHODS):
        for i,block in enumerate(blocks):
            for label in orders[(i+mindex)%len(orders)]:
                ident=block['id']+'-'+method+'-'+str(labels.index(label))
                schedule.append(dict(id=ident,block_id=block['id'],method=method,notice=label))
    assert len(set(x['id'] for x in schedule))==96
    assert set(Counter((x['method'],x['notice']) for x in schedule).values())=={8}
    save('blocks.json',blocks)
    save('schedule.json',schedule)
    save('freshness.json',dict(seed=SEED, historical_sources=bindings, cases=[matrix.audit_block(b) for b in blocks]))


if __name__=='__main__':
    main()
