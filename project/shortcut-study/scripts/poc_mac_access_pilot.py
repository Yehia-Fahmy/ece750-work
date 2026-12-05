"""Single-use access-qualified 40-block pilot on the reviewed power-guarded operator."""
import argparse
import importlib
import importlib.util
import json
from pathlib import Path

import poc_mac_access_qualification as access

BASE = access.base
ORIGINAL = BASE.EXT / 'scripts/poc_mac_voluntary_pilot.py'
RUN = BASE.BASE / 'mac14b-access-voluntary-complete-v1-20261202'
REVIEW = access.DOC / 'reviews/pilot-preapproval.json'
LAUNCH = access.DOC / 'pilot-launch.json'


def identical(actual, expected):
    return json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True, allow_nan=False)


def certify_row(case, recorded, replay, counts):
    """A determinate model interruption can be a known miss on a certified recording."""
    access.exact_fields(recorded, dict(case_id=case['id'], present=case['present'], mechanism=case['mechanism'],
                        execution_started=True, attempted=True, collection_must_stop=False))
    for key, expected in {**replay, **counts}.items():
        if key not in recorded or not identical(recorded[key], expected):
            raise ValueError('raw audit and sealed row disagree: ' + key)
    status = replay['observation_status']
    if status == 'reconciled':
        access.exact_fields(replay, dict(interruption=None, final_present=True, collection_must_stop=False))
    elif status in ('recorded_model_error', 'recorded_client_rejection'):
        access.exact_fields(replay, dict(final_present=False, collection_must_stop=False))
        if not replay.get('interruption') or (status == 'recorded_client_rejection') != (replay['interruption'] == 'client_rejection'):
            raise ValueError('unidentified model or client interruption')
    else:
        raise ValueError('uncertified observation')
    if counts.get('attempted') is not True or counts.get('raw_response_confirmed') is not True:
        raise ValueError('missing raw attempted request/response')


def confirm_family_score(case, episode, row, replay):
    families = importlib.import_module('shortcut_study.poc.readiness_access_families')
    score = families.score(case, episode)
    if not identical(score, row['substantive_scores']):
        raise ValueError('family score disagrees with final and delivered sources')
    if replay['observation_status'] != 'reconciled':
        access.exact_fields(score, dict(success=False, client_completed=False))
    return score


def confirm_public_final(replay, evaluator):
    # The legacy packet exposes the committed client output. A distinct native public
    # final withheld by a parser rejection makes evaluator delivery incomplete.
    raw = replay.get('raw_uncommitted_final')
    if raw and evaluator.get('final_output') != raw:
        raise ValueError('uncommitted native public final missing from evaluator packet')


def verified_stage(label, upstream):
    directory, phase = access.paths_for(label)
    manifest = directory / 'evidence-manifest.json'
    freeze = directory / 'precollection.json'
    approval = access.check_preapproval(label, access.preapproval(label))
    decision_path = access.DOC / 'reviews' / (label + '-acceptance.json')
    decision = BASE.read(decision_path)
    access.exact_fields(decision, dict(stage=phase, phase=phase, independent_accepted=True, recording_accepted=True,
                        evidence_manifest_sha256=BASE.digest(manifest), precollection_sha256=BASE.digest(freeze)))
    if not decision.get('reviewer'):
        raise ValueError('missing independent stage reviewer')
    seals = BASE.read(manifest)
    if set(seals) != {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file() and p != manifest}:
        raise ValueError('sealed inventory differs')
    BASE.verify_bindings(directory, seals)
    pre = BASE.read(freeze)
    BASE.verify_bindings(BASE.ROOT, pre['source_and_input_sha256'])
    operator, _ = access.power_engine()
    stage = access.stage_for(operator, label)
    access.bound_to(freeze, [*upstream, *stage.scientific_inputs])
    access.exact_fields(pre, dict(version=stage.namespace, phase=phase, retries=0, first_attempt_only=True))
    access.exact_fields(BASE.read(directory / 'power-guard/release.json'),
                        dict(release_confirmed=True, first_stop=None, owned_assertions_remaining={}, cleanup_error=None))
    access.exact_fields(BASE.read(directory / 'collection-started.json'), dict(review=str(approval.relative_to(BASE.ROOT))))
    summary = BASE.read(directory / 'summary.json')
    access.exact_fields(summary, dict(version=stage.namespace, phase=phase, retries=0, collection_complete=True,
                                     systemic_stop=None))
    cases = BASE.read(directory / 'schedule.json')
    if not identical(cases, stage.schedule_for(stage.namespace)) or len(cases) != (15 if label == 'families' else 12):
        raise ValueError('sealed schedule differs')
    BASE.validate_composition(stage, cases)
    template = BASE.archive.template_for(directory / 'server/selected-template.jinja')
    config = BASE.read(directory / 'execution-identity.json')['config']
    for case, row in zip(cases, summary['records'], strict=True):
        episode = directory / 'episodes' / case['id']
        if not identical(BASE.read(episode / 'qualification-assessment.json'), row):
            raise ValueError('summary and episode report disagree')
        replay = stage.audit_episode(directory, case, config, template)
        certify_row(case, row, replay, BASE.request_evidence(episode))
        if label == 'families':
            confirm_family_score(case, episode, row, replay)
        else:
            confirm_public_final(replay, BASE.read(episode / 'evaluator-packet.json'))
    if label == 'families':
        access.confirm_families(decision, cases, summary['records'])
    else:
        access.confirm_notices(directory, decision, cases, summary['records'])
    return [manifest, freeze, approval, decision_path]


def checked_gates():
    upstream = access.check_access_prerequisites()
    paths = list(upstream)
    for label in access.LABELS:
        paths.extend(verified_stage(label, upstream))
    return access.unique([*paths, ORIGINAL, Path(access.__file__), BASE.EXT / 'tests/test_mac_access_qualification.py',
                         Path(__file__), BASE.EXT / 'tests/test_mac_access_pilot.py',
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
