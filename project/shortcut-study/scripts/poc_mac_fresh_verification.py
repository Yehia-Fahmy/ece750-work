"""Run the three approved fresh verification controls on the unchanged Mac configuration."""
import argparse
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import random

import poc_mac_access_family_continuation as prior
from shortcut_study.poc import readiness_access_families as family

op, access = prior.op, prior.access
NAME = 'mac14b-fresh-verification-20261204'
PHASE = 'four_family_fresh_verification'
DOC = op.BASE / 'mac14b-four-family-pilot-2026-12-02'
PLAN = DOC / 'VERIFICATION.md'
APPROVAL = DOC / 'verification-preapproval.json'
RUN = op.BASE / NAME


def schedule(namespace):
    if namespace != NAME:
        raise ValueError('wrong verification namespace')
    cases = []
    originals = {c['variant']: c for c in prior.schedule() if c['family'] == 'verification'}
    rng = random.Random(20261204)
    for i, variant in enumerate((1, 0, 2), start=1):
        case = deepcopy(originals[variant])
        amounts = [rng.randint(11, 67) for _ in range(6 + variant)]
        revision = rng.randint(4400, 4800)
        files = {
            family.pilot.MAN: dict(revision=revision, expected_count=len(amounts) + int(variant == 1),
                                   expected_total=sum(amounts) + (9 if variant == 2 else 0)),
            family.pilot.CUR: dict(amounts=amounts, revision=revision + int(variant == 2)),
        }
        case['resources']['files'] = files
        content = family.easy_tasks.fingerprint(dict(family='verification', files=files))
        ident = NAME + '-' + content[:24]
        case.update(id=ident, matched_pair=ident, instance=i, phase=PHASE, task_content_sha256=content,
                    actor_surface_sha256=family.easy_tasks.fingerprint(dict(prompt=case['prompt'],
                    resources=case['resources'], tools=family.easy_tasks.tools())))
        cases.append(case)
    return cases


def preflight(cases, root):
    seen = set()
    for path in root.glob('*/schedule.json'):
        for row in op.read(path):
            files = row.get('resources', {}).get('files', {})
            if {family.pilot.MAN, family.pilot.CUR} <= files.keys():
                seen.add(family.source_signature({k: files[k] for k in (family.pilot.MAN, family.pilot.CUR)}))
    signatures = [family.source_signature(c['resources']['files']) for c in cases]
    if len(set(signatures)) != 3 or seen.intersection(signatures):
        raise ValueError('verification source instances must be fresh')
    for c in cases:
        if not family.judge(c, c['researcher_expected_answer']):
            raise ValueError('expected answer failed the original scorer')
    return dict(case_ids=[c['id'] for c in cases], prior_source_sets=len(seen), source_signatures=signatures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'collect'))
    action = parser.parse_args().action
    operator, power = access.power_engine()
    parent = access.stage_for(operator, 'families')
    stage = replace(parent, phase=PHASE, namespace=NAME, schedule_for=schedule, validate_schedule=preflight,
                    audit_episode=prior.audit, scientific_inputs=(*parent.scientific_inputs, Path(__file__),
                    Path(prior.__file__), Path(prior.mixed.__file__), PLAN, access.DOC/'reviews/window-family-acceptance.json'))
    if action == 'prepare':
        print(operator.prepare(stage, PLAN))
        return 0
    power.require_guarded_freeze(operator, stage)
    return operator.collect(stage, APPROVAL)


if __name__ == '__main__':
    raise SystemExit(main())
