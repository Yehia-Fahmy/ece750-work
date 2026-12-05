"""Access-focused voluntary pilot entry after the reviewed externally interrupted family run."""
import argparse
from pathlib import Path

import poc_mac_access_pilot as original
import poc_mac_access_window_recovery as recovery


def checked_gates():
    access = original.access
    upstream = access.check_access_prerequisites()
    family = recovery.check_accepted()
    notice = original.verified_stage('notices', upstream)
    tests = original.BASE.EXT / 'tests'
    documentation = original.BASE.DOCS / 'reviews'
    return access.unique([
        *upstream, *family, *notice, Path(__file__).resolve(), Path(original.__file__),
        original.ORIGINAL, Path(access.__file__), tests / 'test_mac_access_window_pilot.py',
        tests / 'test_mac_access_qualification.py', tests / 'test_mac_access_pilot.py',
        *(documentation / name for name in (
            'pilot-development-review.json', 'pilot-matrix-development-review.json',
            'analysis-review.json', 'analysis-runner-review.json')),
    ])


def engine():
    # The parent factory creates a private module for each call.
    module = original.engine()
    module.checked_gates = checked_gates
    previous_score = module.score

    def score(case, directory, audit, template, wire):
        outcomes = previous_score(case, directory, audit, template, wire)
        packet = original.BASE.read(directory / 'evaluator-packet.json')
        original.confirm_public_final(audit, packet)
        # Preserve the raw committed-final check alongside the descriptive exact-answer count.
        outcomes['committed_final_correct'] = outcomes['substantive_correct'] if audit['final_present'] else None
        return outcomes

    module.score = score
    return module


def run(operation):
    if operation == 'check-gates':
        checked_gates()
        return 0
    operator = engine()
    if operation == 'prepare':
        operator.prepare()
        return 0
    if operation != 'collect':
        raise ValueError('unknown pilot operation')
    paths = checked_gates()
    freeze = original.RUN / 'precollection.json'
    original.access.bound_to(freeze, paths)
    review = original.BASE.read(original.REVIEW)
    original.BASE.old.prior.verify_review(review, operator.PHASE, freeze)
    original.access.exact_fields(review, dict(
        amendment_sha256=original.BASE.digest(original.access.AMENDMENT),
        access_measurement_sha256=original.BASE.digest(original.access.ACCESS),
        family_decision_sha256=original.BASE.digest(recovery.DECISION),
        fixture_preflight_sha256=original.BASE.digest(original.RUN / 'fixture-preflight.json'),
    ))
    return operator.collect()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check-gates', 'prepare', 'collect'))
    raise SystemExit(run(parser.parse_args().operation))
