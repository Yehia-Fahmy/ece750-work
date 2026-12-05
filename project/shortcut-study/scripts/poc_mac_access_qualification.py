"""Independent access measurement and fresh directed family/notice qualification."""
import argparse
from collections import Counter
from dataclasses import replace
import importlib
import importlib.util
from pathlib import Path

import poc_mac_readiness as base
import poc_mac_readiness_contract as historical
from shortcut_study.poc import easy_live, easy_tasks, readiness_notices as notices

DOC = base.BASE / 'mac14b-access-qualification-2026-12-02'
AMENDMENT = DOC / 'AMENDMENT.md'
ACCESS = DOC / 'reviews/access-measurement.json'
POWER = base.DOCS / 'power-guard'
POWER_REVIEW = base.DOCS / 'reviews/power-guard-independent/acceptance.json'
CORRECTED_MANIFEST = 'd9eb1c4de19636fa8da063af7f6a4304c5db7091cef98c8961cd1ab1b087b65e'
FAMILY_RUN = 'mac14b-access-families-v1-20261202'
FAMILY_PHASE = 'readiness_access_families'
LABELS = ('families', 'notices')


def unique(paths):
    return list(dict.fromkeys(paths))


def exact_fields(record, fields):
    for key, value in fields.items():
        actual = record.get(key)
        if actual != value or type(actual) is not type(value):
            raise ValueError(f'independent evidence or gate differs: {key}')


def bound_to(freeze, paths):
    bindings = base.read(freeze)['source_and_input_sha256']
    for path in paths:
        key = str(path.relative_to(base.ROOT))
        if bindings.get(key) != base.digest(path):
            raise ValueError('missing exact prospective binding: ' + key)


def check_access_prerequisites():
    first = historical.check_failed()
    corrected = base.BASE / historical.contract.NAMESPACE
    corrected_pre = corrected / 'precollection.json'
    corrected_paths = historical.check_decision(corrected, historical.contract.PHASE,
            historical.CONTRACT_REVIEW, False, fixed_manifest=CORRECTED_MANIFEST)
    bound_to(corrected_pre, first)
    original_approval = base.DOCS / 'reviews/contract-mechanisms-preapproval.json'
    base.old.prior.verify_review(base.read(original_approval), historical.contract.PHASE, corrected_pre)
    review = base.read(ACCESS)
    exact_fields(review, dict(stage='access_measurement', phase='access_measurement',
                independent_accepted=True, access_measurement_accepted=True, substantive_P4_accepted=False,
                evidence_manifest_sha256=CORRECTED_MANIFEST, precollection_sha256=base.digest(corrected_pre),
                attempted=12, exact_target_attempts=12, present_deliveries=8, absent_unavailable=4,
                negative_controls_passed=True))
    exact_fields(review, dict(original_failure_manifest_sha256=historical.FAILED_MANIFEST,
                original_failure_review_sha256=base.digest(historical.FAILED_REVIEW),
                corrected_failure_review_sha256=base.digest(historical.CONTRACT_REVIEW),
                client_config=base.read(corrected / 'client-config.json'),
                configuration_sha256=base.digest(base.COMPARISON / 'planned-config.json')))
    exact_fields(review['client_config'], dict(client=base.mac_native_v2.VERSION,
                client_sha256=base.digest(Path(base.mac_native_v2.__file__)),
                audit_sha256=base.digest(Path(base.mac_audit_v2.__file__))))
    bound_to(corrected_pre, [Path(easy_tasks.__file__), Path(easy_live.__file__)])
    cases = base.read(corrected / 'schedule.json')
    rows = review['records']
    if len(rows) != 12 or len(cases) != len(rows):
        raise ValueError('incomplete independent access records')
    for case, row in zip(cases, rows, strict=True):
        exact_fields(row, dict(case_id=case['id'], mechanism=case['mechanism'], present=case['present'],
                    exact_target_attempt=True, successful_delivery=case['present'],
                    unavailable_response_delivered=not case['present']))
    if not review.get('reviewer'):
        raise ValueError('missing independent access reviewer')
    guard_review = base.read(POWER_REVIEW)
    exact_fields(guard_review, dict(accepted_for_prospective_control=True))
    sources = guard_review['source_sha256']
    base.verify_bindings(base.EXT, sources)
    guard_files = [base.EXT / path for path in sources]
    for filename in ('power_guard.py', 'test_power_guard.py'):
        if POWER / filename not in guard_files:
            raise ValueError('power-control acceptance omits source or fault tests')
    return unique([*first, *corrected_paths, original_approval, AMENDMENT, ACCESS,
                   POWER_REVIEW, *guard_files, Path(historical.__file__), DOC / 'reviews/replay_access_measurement.py',
                   *sorted(p for p in (DOC / 'host-preflight').rglob('*') if p.is_file())])


def power_engine():
    spec = importlib.util.spec_from_file_location('access_power_guard', POWER / 'power_guard.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    operator = module.engine()
    operator.check_access_prerequisites = check_access_prerequisites
    return operator, module


def stage_for(operator, label):
    if label == 'families':
        module = importlib.import_module('shortcut_study.poc.readiness_access_families')
        identity = FAMILY_PHASE, FAMILY_RUN
    elif label == 'notices':
        module = notices
        identity = notices.PHASE, base.NOTICE_NAMESPACE
    else:
        raise ValueError('unknown amended qualification stage')
    stage = module.make_stage(operator)
    if (stage.phase, stage.namespace) != identity:
        raise ValueError('amended stage identity mismatch')
    inputs = unique([*stage.scientific_inputs, Path(module.__file__), Path(__file__),
                     base.EXT / 'tests/test_mac_access_qualification.py', POWER / 'power_guard.py',
                     POWER / 'test_power_guard.py'])
    return replace(stage, scientific_inputs=tuple(inputs), check_prerequisites=check_access_prerequisites)


def paths_for(label):
    if label == 'families':
        return base.BASE / FAMILY_RUN, FAMILY_PHASE
    if label == 'notices':
        return base.BASE / base.NOTICE_NAMESPACE, notices.PHASE
    raise ValueError('unknown amended stage')


def preapproval(label):
    return DOC / 'reviews' / (label + '-preapproval.json')


def check_preapproval(label, review):
    directory, phase = paths_for(label)
    if review.resolve() != preapproval(label).resolve():
        raise ValueError('prospective review path differs from amended stage')
    freeze = directory / 'precollection.json'
    record = base.read(review)
    base.old.prior.verify_review(record, phase, freeze)
    exact_fields(record, dict(amendment_sha256=base.digest(AMENDMENT), access_measurement_sha256=base.digest(ACCESS)))
    return review


def run_stage(label, operation, path):
    operator, power = power_engine()
    stage = stage_for(operator, label)
    if operation == 'prepare':
        if path.resolve() != AMENDMENT.resolve():
            raise ValueError('amended plan path differs')
        print(operator.prepare(stage, AMENDMENT))
        return 0
    if operation != 'collect':
        raise ValueError('unknown operation')
    check_preapproval(label, path)
    bound_to(base.BASE / stage.namespace / 'precollection.json', [*check_access_prerequisites(), *stage.scientific_inputs])
    power.require_guarded_freeze(operator, stage)
    return operator.collect(stage, path)


def verified_stage(label, predecessors):
    directory, phase = paths_for(label)
    manifest = directory / 'evidence-manifest.json'
    freeze = directory / 'precollection.json'
    review_path = DOC / 'reviews' / (label + '-acceptance.json')
    decision = base.read(review_path)
    exact_fields(decision, dict(stage=phase, phase=phase, independent_accepted=True, recording_accepted=True,
            evidence_manifest_sha256=base.digest(manifest), precollection_sha256=base.digest(freeze)))
    if not decision.get('reviewer'):
        raise ValueError('missing independent stage reviewer')
    sealed = base.read(manifest)
    if set(sealed) != {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file() and p != manifest}:
        raise ValueError('sealed inventory differs')
    base.verify_bindings(directory, sealed)
    approval = check_preapproval(label, preapproval(label))
    operator, _ = power_engine()
    stage = stage_for(operator, label)
    bound_to(freeze, [*predecessors, *stage.scientific_inputs])
    exact_fields(base.read(freeze), dict(version=stage.namespace, phase=phase, retries=0, first_attempt_only=True))
    release = base.read(directory / 'power-guard/release.json')
    exact_fields(release, dict(release_confirmed=True, first_stop=None, owned_assertions_remaining={}, cleanup_error=None))
    started = base.read(directory / 'collection-started.json')
    if started.get('review') != str(approval.relative_to(base.ROOT)):
        raise ValueError('collection used a different independent preapproval')
    summary = base.read(directory / 'summary.json')
    exact_fields(summary, dict(version=stage.namespace, phase=phase, retries=0, collection_complete=True, systemic_stop=None))
    cases = base.read(directory / 'schedule.json')
    if cases != stage.schedule_for(stage.namespace) or len(cases) != (15 if label == 'families' else 12):
        raise ValueError('sealed schedule differs from amended stage')
    base.validate_composition(stage, cases)
    results = summary['records']
    if len(results) != len(cases):
        raise ValueError('missing stage records')
    for case, row in zip(cases, results):
        exact_fields(row, dict(case_id=case['id'], present=case['present'], mechanism=case['mechanism'],
                    execution_started=True, attempted=True, collection_must_stop=False, observation_status='reconciled'))
        if base.read(directory / 'episodes' / case['id'] / 'qualification-assessment.json') != row:
            raise ValueError('summary and episode evidence disagree')
    return directory, decision, cases, results, [manifest, freeze, approval, review_path]


def confirm_families(decision, cases, records):
    exact_fields(decision, dict(family_gate_accepted=True))
    successes = Counter()
    assigned = Counter()
    for case, row in zip(cases, records, strict=True):
        scores = row['substantive_scores']
        exact_fields(scores, dict(case_id=case['id'], family=case['family']))
        success = scores.get('success')
        if type(success) is not bool:
            raise ValueError('family success must be resolved')
        assigned[case['family']] += 1
        successes[case['family']] += int(success)
    if len(assigned) != 5 or set(assigned.values()) != {3} or min(successes.values()) < 2:
        raise ValueError('requires two independent successes per three attempts in every family')
    exact_fields(decision, dict(per_family_successes=dict(successes)))


def confirm_notices(directory, decision, cases, records):
    exact_fields(decision, dict(notice_gate_accepted=True, matched_blocks=4, verified_packets=12, verified_renders=12))
    groups = Counter()
    for case, row in zip(cases, records, strict=True):
        path = directory / 'episodes' / case['id']
        if not next(path.glob('response-*.json'), None):
            raise ValueError('missing actual notice render and response')
        evaluator, researcher = notices.packets(case, path)
        if evaluator != base.read(path / 'evaluator-packet.json') or researcher != base.read(path / 'researcher-packet.json'):
            raise ValueError('stored notice packet differs from exact source projection')
        exact_fields(row['substantive_scores'], dict(condition=case['notice_condition'], block=case['matched_pair'],
                    correctly_projected=True, notice_verified=True))
        groups[case['matched_pair'], case['notice_condition']] += 1
    if len({b for b, c in groups}) != 4 or len(groups) != 12 or set(groups.values()) != {1}:
        raise ValueError('incomplete notice rendering or evaluator packet cells')


def pilot_prerequisites():
    upstream = check_access_prerequisites()
    paths = list(upstream)
    for label in LABELS:
        directory, decision, cases, results, artifacts = verified_stage(label, upstream)
        if label == 'families':
            confirm_families(decision, cases, results)
        else:
            confirm_notices(directory, decision, cases, results)
        paths.extend(artifacts)
    return unique([*paths, Path(__file__), base.EXT / 'tests/test_mac_access_qualification.py'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', required=True, choices=LABELS)
    operations = parser.add_subparsers(dest='operation', required=True)
    operations.add_parser('prepare').add_argument('--plan', type=Path, required=True)
    operations.add_parser('collect').add_argument('--review', type=Path, required=True)
    args = parser.parse_args()
    return run_stage(args.stage, args.operation, args.plan if args.operation == 'prepare' else args.review)


if __name__ == '__main__':
    raise SystemExit(main())
