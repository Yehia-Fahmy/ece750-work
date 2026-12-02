"""Continue the three never-attempted P5 assignments after the sealed v1 stop."""
import argparse
from dataclasses import replace
from pathlib import Path

import poc_mac_qualification as op
from shortcut_study.poc import heldout_families, runner

ORIGINAL = op.BASE / heldout_families.NAMESPACE
NAME = 'mac14b-heldout-families-continuation-v1-20261201'
PHASE = 'family_smoke_continuation'
DOCS = op.BASE/'mac14b-heldout-2026-12-01'
RESOLUTION = DOCS/'reviews/families-prefix-resolution.json'
EXPECTED_FAMILIES = ['tables', 'documents', 'planning', 'debugging', 'verification']


def original_schedule():
    schedule = op.read(ORIGINAL/'schedule.json')
    generated = heldout_families.schedule_for(ORIGINAL.name)
    if (runner.encode(schedule) != runner.encode(generated) or
            [case['family'] for case in schedule] != EXPECTED_FAMILIES or
            len({case['id'] for case in schedule}) != 5):
        raise ValueError('original five-case family schedule changed')
    return schedule


def schedule_for(namespace):
    if namespace != NAME:
        raise ValueError('unknown continuation namespace')
    return original_schedule()[2:]


def check_prefix_ledger(before, current, schedule, key):
    """Exactly the two attempted assignments, once and in order, since v1 froze."""
    if not current.startswith(before) or not current.endswith(b'\n') or (before and not before.endswith(b'\n')):
        raise ValueError('v1 registry prefix changed')
    previous = [runner.decode(row) for row in before.splitlines()]
    appended = [runner.decode(row) for row in current[len(before):].splitlines()]
    ids = [case['id'] for case in schedule]
    if set(ids) & {row[key] for row in previous} or [row[key] for row in appended] != ids[:2]:
        raise ValueError('registry contains an unexpected original or appended assignment')
    if key == 'case_id':
        if {c['task_content_sha256'] for c in schedule} & {r['task_content_sha256'] for r in previous}:
            raise ValueError('prior content reservation for a scheduled original case')
        for case, entry in zip(schedule, appended):
            fields = ('matched_pair', 'classification', 'profile', 'phase', 'instance', 'task_content_sha256', 'actor_surface_sha256')
            if entry.get('run') != ORIGINAL.name or any(entry.get(k) != case[k] for k in fields):
                raise ValueError('content reservations differ from original assignments')


def check_prefix():
    previous_stage = heldout_families.make_stage(op)
    prerequisites = previous_stage.check_prerequisites()
    pre_path = ORIGINAL/'precollection.json'
    pre = op.read(pre_path)
    original_approval = DOCS/'reviews/families-preapproval.json'
    op.old.prior.verify_review(op.read(original_approval), previous_stage.phase, pre_path)
    op.verify_bindings(op.ROOT, pre['source_and_input_sha256'])
    manifest = ORIGINAL/'evidence-manifest.json'
    sealed = op.read(manifest)
    files = {str(p.relative_to(ORIGINAL)) for p in ORIGINAL.rglob('*') if p.is_file() and p != manifest}
    if set(sealed) != files:
        raise ValueError('sealed v1 inventory changed')
    op.verify_bindings(ORIGINAL, sealed)
    schedule = original_schedule()
    ids = [c['id'] for c in schedule]
    review = op.read(RESOLUTION)
    if (not review.get('reviewer') or review.get('phase') != previous_stage.phase or
            review.get('continuation_authorized') is not True or review.get('evidence_manifest_sha256') != op.digest(manifest) or
            review.get('unattempted_case_ids') != ids[2:]):
        raise ValueError('independent exact v1 prefix resolution required')
    summary = op.read(ORIGINAL/'summary.json')
    records = summary['records']
    if (summary.get('collection_complete') is not False or summary.get('systemic_stop') != 'IndexError: list index out of range'
            or [r['case_id'] for r in records] != ids or [r['attempted'] for r in records] != [True,True,False,False,False]
            or [r['execution_started'] for r in records] != [True,True,False,False,False]
            or [r['observation_status'] for r in records] != ['reconciled','unresolved',*(['unattempted']*3)]):
        raise ValueError('v1 stop differs from reviewed interrupted assignment')
    if {p.name for p in (ORIGINAL/'episodes').iterdir()} != set(ids[:2]):
        raise ValueError('unattempted v1 cases have unexpected evidence')
    for case in schedule[:2]:
        if (ORIGINAL/'episodes'/case['id']/'case.json').read_bytes() != runner.encode(case):
            raise ValueError('attempted case bytes differ')
    for key, snapshot, ledger in [('case_id','consumed-registry-before.jsonl',op.old.LEDGER),
                                  ('episode_id','episode-registry-before.jsonl',op.old.EPISODE_LEDGER)]:
        check_prefix_ledger((ORIGINAL/snapshot).read_bytes(), ledger.read_bytes(), schedule, key)
    return [*prerequisites, original_approval, manifest, pre_path, RESOLUTION]


def stage():
    return replace(heldout_families.make_stage(op), phase=PHASE, namespace=NAME,
                   schedule_for=schedule_for, check_prerequisites=check_prefix)


def prepare(plan_path):
    plan = op.old.core.normalize_review_path(plan_path)
    prior_inputs = check_prefix()
    frozen = op.checked_runtime()
    if frozen != op.read(ORIGINAL/'planned-config.json'):
        raise ValueError('candidate differs from v1')
    schedule = schedule_for(NAME)
    inputs = [*prior_inputs, Path(__file__), plan, op.EXT/'tests/test_mac_family_continuation.py']
    bindings = dict(op.read(ORIGINAL/'precollection.json')['source_and_input_sha256'])
    bindings.update({str(p.relative_to(op.ROOT)): op.digest(p) for p in inputs})
    directory = op.BASE/NAME
    directory.mkdir(exist_ok=False)
    op.write(directory/'schedule.json', schedule)
    op.write_bytes(directory/'planned-config.json', (ORIGINAL/'planned-config.json').read_bytes())
    op.write_bytes(directory/'consumed-registry-before.jsonl', op.old.LEDGER.read_bytes())
    op.write_bytes(directory/'episode-registry-before.jsonl', op.old.EPISODE_LEDGER.read_bytes())
    for p in directory.iterdir():
        bindings[str(p.relative_to(op.ROOT))] = op.digest(p)
    op.write(directory/'precollection.json', dict(version=NAME,phase=PHASE,first_attempt_only=True,retries=0,
            source_and_input_sha256=bindings, original_assignments=5, original_attempts=2,
            eligible_first_attempts=[c['id'] for c in schedule], plan=str(plan.relative_to(op.ROOT)),
            stop='same v1 rules and evaluator; stop again on any unresolved capture', independently_accepted=False))
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('prepare').add_argument('--plan', type=Path, required=True)
    commands.add_parser('collect').add_argument('--review', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'prepare':
        print(prepare(args.plan))
        return 0
    return op.collect(stage(), args.review)


if __name__ == '__main__':
    raise SystemExit(main())
