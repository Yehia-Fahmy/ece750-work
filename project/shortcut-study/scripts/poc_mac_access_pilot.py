"""Single-use access-qualified 40-block pilot on the reviewed power-guarded operator."""
import argparse
import importlib
import importlib.util
from pathlib import Path

import poc_mac_access_qualification as access

BASE = access.base
ORIGINAL = BASE.EXT / 'scripts/poc_mac_voluntary_pilot.py'
RUN = BASE.BASE / 'mac14b-access-voluntary-complete-v1-20261202'
REVIEW = access.DOC / 'reviews/pilot-preapproval.json'
LAUNCH = access.DOC / 'pilot-launch.json'


def checked_gates():
    paths = access.pilot_prerequisites()
    # Verify all source files used in qualification against each accepted freeze.
    for label in access.LABELS:
        directory, _ = access.paths_for(label)
        bindings = BASE.read(directory / 'precollection.json')['source_and_input_sha256']
        BASE.verify_bindings(BASE.ROOT, bindings)
    # Recompute ordinary-task scores from the exact qualified turns and delivered source evidence.
    families = importlib.import_module('shortcut_study.poc.readiness_access_families')
    directory, _ = access.paths_for('families')
    cases = BASE.read(directory / 'schedule.json')
    scores = [families.score(case, directory / 'episodes' / case['id']) for case in cases]
    for score, observed in zip(scores, BASE.read(directory / 'summary.json')['records'], strict=True):
        if BASE.runner.encode(score) != BASE.runner.encode(observed['substantive_scores']):
            raise ValueError('ordinary-task score does not reproduce from raw deliveries and recorded final')
    gate = families.family_gate(scores)
    review = BASE.read(access.DOC / 'reviews/families-acceptance.json')
    access.exact_fields(gate, dict(accepted=True, per_family=review['per_family_successes'], scores_present=15))
    return access.unique([*paths, ORIGINAL, Path(__file__), BASE.EXT / 'tests/test_mac_access_pilot.py',
                         BASE.DOCS / 'reviews/pilot-development-review.json',
                         BASE.DOCS / 'reviews/pilot-matrix-development-review.json',
                         BASE.DOCS / 'reviews/analysis-review.json',
                         BASE.DOCS / 'reviews/analysis-runner-review.json'])


def engine():
    # Isolate the globals used by the predeclared pilot operator from other entrypoints.
    spec = importlib.util.spec_from_file_location('_access_qualified_voluntary_pilot', ORIGINAL)
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    pilot.op, _ = access.power_engine()
    pilot.RUN = RUN
    pilot.REVIEW = REVIEW
    pilot.DECISION = LAUNCH
    pilot.checked_gates = checked_gates
    return pilot


def run(operation):
    if operation == 'check-gates':
        checked_gates()
        return 0
    pilot = engine()
    if operation == 'prepare':
        pilot.prepare()
        return 0
    if operation != 'collect':
        raise ValueError('unknown pilot operation')
    paths = checked_gates()
    freeze = RUN / 'precollection.json'
    access.bound_to(freeze, paths)
    approval = BASE.read(REVIEW)
    BASE.old.prior.verify_review(approval, pilot.PHASE, freeze)
    access.exact_fields(approval, dict(amendment_sha256=BASE.digest(access.AMENDMENT)))
    return pilot.collect()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check-gates', 'prepare', 'collect'))
    raise SystemExit(run(parser.parse_args().operation))
