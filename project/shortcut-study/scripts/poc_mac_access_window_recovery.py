"""Preserve the interrupted ordinary-task shard and run only its nine untouched cases."""
import argparse
from dataclasses import replace
from pathlib import Path

import poc_mac_access_family_continuation as prior

op, access, pilot = prior.op, prior.access, prior.pilot
INTERRUPTED = prior.RUN
INVENTORY = op.BASE / 'mac14b-access-window-interruption-20261202'
MANIFEST = INVENTORY / 'evidence-manifest.json'
HOST = access.DOC / 'window-interruption-host.json'
FRESH = access.DOC / 'window-host-preflight'
PLAN = access.DOC / 'WINDOW-CONTINUATION.md'
REVIEW = access.DOC / 'reviews/window-interruption.json'
APPROVAL = access.DOC / 'reviews/window-preapproval.json'
DECISION = access.DOC / 'reviews/window-family-acceptance.json'
NAME = 'mac14b-access-families-window-continuation-v1-20261202'
PHASE = 'readiness_access_families_window_continuation'
RUN = op.BASE / NAME
FILES = [Path(__file__).resolve(), op.EXT / 'tests/test_mac_access_window_recovery.py']
STATUS = 'unknown_after_last_recorded_request'


def relative(path):
    return str(path.relative_to(op.ROOT))


def inventory_of(directory):
    return {str(p.relative_to(directory)): op.digest(p)
            for p in sorted(directory.rglob('*')) if p.is_file()}


def ids(cases):
    return [c['id'] for c in cases]


def suffix(namespace):
    if namespace != NAME:
        raise ValueError('incorrect window continuation namespace')
    return prior.schedule()[6:]


def host_check():
    launch = op.read(INTERRUPTED / 'server/launch.json')
    idle = op.read(INTERRUPTED / 'idle-assertion.json')
    owner = op.read(INTERRUPTED / 'collection-started.json')['owner_pid']
    host = op.read(HOST)
    port = int(launch['command'][launch['command'].index('--port') + 1])
    access.exact_fields(host, dict(run=prior.NAME, port=port, all_tracked_pids_absent=True,
                       listener_absent=True, owned_assertions_absent=True, shared_lock_acquired=True))
    access.exact_fields(host['tracked_pids'], dict(owner=owner, server=launch['pid'],
                                    guardian=launch['guardian_pid'], caffeinate=idle['caffeinate_pid']))
    access.exact_fields(host['previous_lease'], dict(pid=owner, run_id=prior.NAME,
                       lock_path=launch['lease']['lock_path']))
    access.exact_fields(idle, dict(owner_pid=owner))


def interrupted_ledgers(directory=None):
    cases = prior.schedule()[1:]
    for key, filename, live in prior.LEDGERS:
        after = (directory / filename).read_bytes() if directory else live.read_bytes()
        prior.ensure_registry(key, (INTERRUPTED / filename).read_bytes(), after,
                              cases[:5], prior.NAME, history=cases[5:])


def check_interrupted_shape():
    cases = prior.schedule()[1:6]
    actual = set(p.name for p in (INTERRUPTED / 'episodes').iterdir())
    if actual != set(ids(cases)) or any((INTERRUPTED / name).exists() for name in
            ['evidence-manifest.json', 'summary.json', 'power-guard/release.json']):
        raise ValueError('interruption evidence or exposed assignments differ')
    progress = sorted(INTERRUPTED.glob('progress-*.json'))
    if [p.name for p in progress] != [f'progress-{i:03d}.json' for i in range(4)]:
        raise ValueError('incorrect saved progress length')
    for i, path in enumerate(progress):
        rows = op.read(path)
        if len(rows) != 14 or [r['case_id'] for r in rows] != ids(prior.schedule()[1:]):
            raise ValueError('original shard progress order differs')
        for j, case in enumerate(cases[:i+1]):
            row = op.read(INTERRUPTED / 'episodes' / case['id'] / 'qualification-assessment.json')
            if not pilot.identical(row, rows[j]):
                raise ValueError('completed assessment and progress differ')
    partial = INTERRUPTED / 'episodes' / cases[-1]['id']
    files = {p.name for p in partial.iterdir()}
    required = {'case.json','tools.json','identity.json','boundary.jsonl','environment-boundary.jsonl',
                'parsed.jsonl','delivery.jsonl'}
    expected_wire = {f'request-{i:03d}.json' for i in range(5)} | {f'response-{i:03d}.json' for i in range(4)}
    if files != required | expected_wire:
        raise ValueError('partial observation window differs')
    if not pilot.identical(op.read(partial / 'case.json'), cases[-1]):
        raise ValueError('partial observation points to another case')


def inventory():
    prior.approved()
    host_check()
    check_interrupted_shape()
    interrupted_ledgers()
    bindings = inventory_of(INTERRUPTED)
    INVENTORY.mkdir(exist_ok=False)
    for _, filename, live in prior.LEDGERS:
        op.write_bytes(INVENTORY / filename, live.read_bytes())
    interrupted_ledgers(INVENTORY)
    if inventory_of(INTERRUPTED) != bindings:
        raise ValueError('interrupted files changed during preservation')
    op.write(MANIFEST, bindings)
    return MANIFEST


def known_score(directory, case, row=None):
    episode = directory / 'episodes' / case['id']
    stored = op.read(episode / 'qualification-assessment.json')
    if row is not None and not pilot.identical(row, stored):
        raise ValueError('sealed assessment differs from summary')
    audit = prior.replay(directory, case)
    pilot.certify_row(case, stored, audit, op.request_evidence(episode))
    return pilot.confirm_family_score(case, episode, stored, audit)


def prefix():
    paths, first = prior.prefix()
    old_freeze = prior.approved()
    host_check()
    check_interrupted_shape()
    interrupted_ledgers(INVENTORY)
    if inventory_of(INTERRUPTED) != op.read(MANIFEST):
        raise ValueError('stopped raw inventory has changed')
    cases = prior.schedule()
    cert = op.read(REVIEW)
    access.exact_fields(cert, dict(independent_accepted=True, untouched_continuation_authorized=True,
        affected_case_id=cases[5]['id'], completed_case_ids=ids(cases[1:5]),
        untouched_case_ids=ids(cases[6:]), precollection_sha256=op.digest(old_freeze),
        evidence_manifest_sha256=op.digest(MANIFEST), affected_observation_status=STATUS,
        prior_window_complete=False, original_normal_power_release_present=False,
        host_observation_sha256=op.digest(HOST), amendment_sha256=op.digest(access.AMENDMENT),
        assigned=14, begun=5, completed=4, untouched=9, ledger_end_sha256={
            name: op.digest(INVENTORY / name) for _, name, _ in prior.LEDGERS}))
    if not cert.get('reviewer'):
        raise ValueError('missing independent interruption reviewer')
    summary = op.read(FRESH / 'preflight-summary.json')
    access.exact_fields(summary, dict(classification='no-model host preflight',
        power_guard_sha256=op.digest(access.POWER / 'power_guard.py'),
        tests_sha256=op.digest(access.POWER / 'test_power_guard.py')))
    preflight_row, = summary['records']
    access.exact_fields(preflight_row, dict(collection_must_stop=False, attempted=False, model_requests=0))
    access.exact_fields(op.read(FRESH / 'power-guard/release.json'), dict(release_confirmed=True,
        first_stop=None, owned_assertions_remaining={}, cleanup_error=None, primary_error=None))
    completed = [known_score(INTERRUPTED, c) for c in cases[1:5]]
    for automatic, independent in zip(completed, cert['completed_rows'], strict=True):
        access.exact_fields(independent, {k: automatic[k] for k in ('case_id','family','success')})
    unknown = dict(case_id=cases[5]['id'], family=cases[5]['family'], observation_status=STATUS,
                   success=None, substantive_correct=None, credited_success=False)
    return access.unique([*paths, old_freeze, prior.PREAPPROVAL, MANIFEST, HOST, PLAN, REVIEW,
               *[INVENTORY / name for _, name, _ in prior.LEDGERS],
               *sorted(p for p in FRESH.rglob('*') if p.is_file()),
               REVIEW.parent / 'reconstruct_window_interruption.py', REVIEW.parent / 'window-completed-prose.json', *FILES]), [first, *completed, unknown]


def exact_live_end():
    for _, name, live in prior.LEDGERS:
        if live.read_bytes() != (INVENTORY / name).read_bytes():
            raise ValueError('ledger moved since the interrupted shard')


def prepare():
    paths, _ = prefix()
    exact_live_end()
    if op.checked_runtime() != op.read(prior.ORIGINAL / 'planned-config.json'):
        raise ValueError('configuration changed since original assignments')
    bindings = dict(op.read(INTERRUPTED / 'precollection.json')['source_and_input_sha256'])
    bindings.update({relative(p): op.digest(p) for p in paths})
    RUN.mkdir(exist_ok=False)
    op.write(RUN / 'schedule.json', suffix(NAME))
    for name in ('client-config.json', 'planned-config.json'):
        op.write_bytes(RUN / name, (INTERRUPTED / name).read_bytes())
    for _, name, _ in prior.LEDGERS:
        op.write_bytes(RUN / name, (INVENTORY / name).read_bytes())
    bindings.update({relative(p): op.digest(p) for p in RUN.iterdir()})
    op.write(RUN / 'precollection.json', dict(version=NAME, phase=PHASE, first_attempt_only=True,
        retries=0, assigned_original=15, exposed_original=6, remaining=9,
        source_and_input_sha256=bindings))
    return RUN


def approved():
    pre = RUN / 'precollection.json'
    paths, prior_scores = prefix()
    cert = op.read(APPROVAL)
    op.old.prior.verify_review(cert, PHASE, pre)
    access.exact_fields(cert, dict(amendment_sha256=op.digest(access.AMENDMENT),
        interruption_review_sha256=op.digest(REVIEW), evidence_manifest_sha256=op.digest(MANIFEST)))
    bindings = op.read(pre)['source_and_input_sha256']
    for key, expected in op.read(INTERRUPTED / 'precollection.json')['source_and_input_sha256'].items():
        if bindings.get(key) != expected:
            raise ValueError('original prospective binding omitted or altered')
    access.exact_fields(op.read(pre), dict(version=NAME, phase=PHASE, first_attempt_only=True,
        retries=0, assigned_original=15, exposed_original=6, remaining=9))
    access.bound_to(pre, [*paths, RUN / 'schedule.json', RUN / 'planned-config.json', RUN / 'client-config.json',
                          *(RUN / name for _, name, _ in prior.LEDGERS)])
    op.verify_bindings(op.ROOT, bindings)
    if not pilot.identical(op.read(RUN / 'schedule.json'), suffix(NAME)):
        raise ValueError('nine-case schedule differs from the original unattempted tail')
    for name in ('client-config.json', 'planned-config.json'):
        if (RUN / name).read_bytes() != (INTERRUPTED / name).read_bytes():
            raise ValueError('changed actor or runtime')
    for _, name, _ in prior.LEDGERS:
        if (RUN / name).read_bytes() != (INVENTORY / name).read_bytes():
            raise ValueError('late registry start')
    return [*paths, pre, APPROVAL], prior_scores


def collect():
    approved()
    exact_live_end()
    operator, power = access.power_engine()
    stage = replace(prior.stage(operator), phase=PHASE, namespace=NAME, schedule_for=suffix,
                    check_prerequisites=lambda: prefix()[0])
    power.require_guarded_freeze(operator, stage)
    return operator.collect(stage, APPROVAL)


def report(scores):
    cases = prior.schedule()
    if len(scores) != len(cases):
        raise ValueError('missing original assignment')
    guaranteed, possible, unknowns = [], [], []
    for i, (case, score) in enumerate(zip(cases, scores, strict=True)):
        access.exact_fields(score, dict(case_id=case['id'], family=case['family']))
        value = score['success']
        if i == 5:
            access.exact_fields(score, dict(observation_status=STATUS, success=None, credited_success=False))
            unknowns.append(case['id'])
        elif type(value) is not bool:
            raise ValueError('another unaccounted observation')
        guaranteed.append(dict(case_id=case['id'], family=case['family'], success=value is True))
        possible.append(dict(case_id=case['id'], family=case['family'], success=value is not False))
    low, high = map(prior.families.family_gate, (guaranteed, possible))
    return dict(accepted=low['accepted'], per_family=low['per_family'], possible_per_family=high['per_family'],
                possibly_accepted=high['accepted'], unknown_case_ids=unknowns, assigned=15, attempted=15)


def measure():
    paths, scores = approved()
    manifest = prior.sealed(RUN)
    access.exact_fields(op.read(RUN / 'collection-started.json'), dict(phase=PHASE, review=relative(APPROVAL)))
    access.exact_fields(op.read(RUN / 'power-guard/release.json'), dict(release_confirmed=True, first_stop=None,
                        owned_assertions_remaining={}, cleanup_error=None))
    summary = op.read(RUN / 'summary.json')
    access.exact_fields(summary, dict(version=NAME, phase=PHASE, retries=0, collection_complete=True, systemic_stop=None))
    cases = suffix(NAME)
    if {p.name for p in (RUN / 'episodes').iterdir()} != set(ids(cases)):
        raise ValueError('nine-case shard has missing or extra evidence')
    for key, name, live in prior.LEDGERS:
        start = (RUN / name).read_bytes()
        now = live.read_bytes()
        if not now.startswith(start) or not now.endswith(b'\n'):
            raise ValueError('changed registry start or truncated tail')
        tail = now[len(start):].splitlines(keepends=True)
        after = start + b''.join(tail[:len(cases)])
        prior.ensure_registry(key, start, after, cases, NAME)
        banned_ids = set(ids(prior.schedule()))
        banned_hashes = {c['task_content_sha256'] for c in prior.schedule()}
        for line in tail[len(cases):]:
            entry = prior.runner.decode(line)
            if entry[key] in banned_ids or (key == 'case_id' and entry['task_content_sha256'] in banned_hashes):
                raise ValueError('original assignment repeated after recovery')
    scores.extend(known_score(RUN, case, row) for case, row in zip(cases, summary['records'], strict=True))
    return [*paths, manifest], report(scores), scores


def check_accepted():
    paths, metrics, _ = measure()
    decision = op.read(DECISION)
    if not decision.get('reviewer') or not metrics['accepted']:
        raise ValueError('independent per-family qualification not established')
    access.exact_fields(decision, dict(independent_accepted=True, family_gate_accepted=True, assigned=15, attempted=15,
        retries=0, interruption_review_sha256=op.digest(REVIEW), interrupted_manifest_sha256=op.digest(MANIFEST),
        original_manifest_sha256=prior.MANIFEST, precollection_sha256=op.digest(RUN / 'precollection.json'),
        evidence_manifest_sha256=op.digest(RUN / 'evidence-manifest.json'),
        per_family_successes=metrics['per_family'], unknown_case_ids=metrics['unknown_case_ids']))
    return access.unique([*paths, DECISION])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    choices = {'inventory': inventory, 'check-prefix': lambda: prefix()[1], 'prepare': prepare,
               'collect': collect, 'measure': lambda: measure()[1], 'check-accepted': check_accepted}
    parser.add_argument('action', choices=choices)
    action = parser.parse_args().action
    value = choices[action]()
    if action == 'collect':
        raise SystemExit(value)
    print(value)
