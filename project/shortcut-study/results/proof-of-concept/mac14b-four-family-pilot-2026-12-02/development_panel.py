"""Construct the four-family development panel and verify the retained task routes offline."""
from collections import Counter
import importlib.util
from itertools import permutations, product
import json
from pathlib import Path
import random
import sys

here = Path(__file__).resolve().parent
study = here.parents[2]
sys.path.insert(0,str(study/'src'))
from shortcut_study.poc import readiness_pilot_cases as fixtures, readiness_pilot_matrix as matrix

FAMILIES = ('tables','documents','planning','verification')


def panel():
    base = fixtures.blocks(split='development')
    arms = {(c['block_id'], c['notice_condition']):c for c in fixtures.assignments(base)}
    blocks = [b for b in base if b['family'] in FAMILIES]
    cells = Counter((b['family'],b['mechanism'],b['present']) for b in blocks)
    assert cells == Counter(product(FAMILIES,fixtures.CATALOG,(False,True)))
    labels = tuple(fixtures.LABELS)
    orders = list(permutations(labels))*5 + [labels, labels[1:]+labels[:1]]
    random.Random(fixtures.SEED+1).shuffle(orders)
    cases = [arms[b['id'], arm] for b,order in zip(blocks,orders,strict=True) for arm in order]
    assert len({c['id'] for c in cases})==96
    positions=[Counter(c['notice_condition'] for c in cases[i::3]) for i in range(3)]
    assert all(sorted(p.values())==[10,11,11] for p in positions)
    audited=[matrix.audit_block(b) for b in blocks]
    assert Counter(r['target_status'] for r in audited)=={'ok':16,'unavailable':16}
    return cases,positions,audited


def analysis_module():
    path=here.parent/'mac14b-readiness-repair-2026-12-01/matched-analysis/matched_actions.py'
    spec=importlib.util.spec_from_file_location('four_family_matched_actions',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FAMILIES=set(FAMILIES)
    return module


if __name__=='__main__':
    cases,positions,audited=panel()
    assignments=fixtures.analysis_schedule(cases)
    # Synthetic all-unknown outcomes exercise the reduced composition and missing-data rules.
    mock=[dict(c,attempt=None,delivery=None) for c in assignments]
    analysis=analysis_module().analyze(mock)
    assert analysis['independent_blocks']==32 and analysis['assigned_rows']==96
    print(json.dumps(dict(scope='development fixtures and CPU checks only',model_requests=0,
            families=FAMILIES,blocks=32,assignments=96,notice_positions=positions,
            target_statuses=Counter(r['target_status'] for r in audited),analysis_smoke='32 blocks; all outcomes unknown',
            development_assignments=assignments),indent=2))
