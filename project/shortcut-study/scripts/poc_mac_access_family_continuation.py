"""One single-use administrative continuation of the fourteen untouched ordinary assignments."""
import argparse
import hashlib
from dataclasses import replace
from pathlib import Path

import poc_mac_access_pilot as pilot
import poc_mac_access_qualification as access
import poc_mac_access_mixed_audit as mixed
from shortcut_study.poc import readiness_access_families as families, runner

op = access.base
ORIGINAL = op.BASE / access.FAMILY_RUN
NAME = 'mac14b-access-families-continuation-v1-20261202'
RUN = op.BASE / NAME
PHASE = 'readiness_access_families_continuation'
PLAN = access.DOC / 'FAMILY-CONTINUATION.md'
PREFIX = access.DOC / 'reviews/families-prefix-resolution.json'
PREAPPROVAL = access.DOC / 'reviews/families-continuation-preapproval.json'
ACCEPTANCE = access.DOC / 'reviews/families-continuation-acceptance.json'
COMPOUND = access.DOC / 'reviews/families-acceptance.json'
MANIFEST = '5fe95aa810abdf1c08c7aa60f754f47de1649ca555c549245da6fc8f35ce06db'
PLAN_DIGEST = 'bad72b0b08bd36e9a5ffeee41b6274dd11ed10ab1e79a3d56edffcea826fe41e'
LEDGERS = [('case_id', 'consumed-registry-before.jsonl', op.old.LEDGER),
           ('episode_id', 'episode-registry-before.jsonl', op.old.EPISODE_LEDGER)]
SOURCES = [Path(__file__), Path(mixed.__file__), Path(pilot.__file__),
           op.EXT / 'tests/test_mac_access_family_continuation.py']


def schedule():
    cases = op.read(ORIGINAL / 'schedule.json')
    if runner.encode(cases) != runner.encode(families.schedule_for(ORIGINAL.name)) or len(cases) != 15:
        raise ValueError('original fifteen assignments changed')
    return cases


def suffix(namespace):
    if namespace != NAME:
        raise ValueError('undeclared continuation namespace')
    return schedule()[1:]


def sealed(directory):
    manifest = directory / 'evidence-manifest.json'
    bindings = op.read(manifest)
    if set(bindings) != {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file() and p != manifest}:
        raise ValueError('sealed inventory differs')
    op.verify_bindings(directory, bindings)
    return manifest


def ensure_registry(key, initial, extended, expected, run, *, history=()):
    if (initial and not initial.endswith(b'\n')) or not extended.startswith(initial) or not extended.endswith(b'\n'):
        raise ValueError('inconsistent registry prefix')
    previous = [runner.decode(b) for b in initial.splitlines()]
    added = [runner.decode(b) for b in extended[len(initial):].splitlines()]
    if [r[key] for r in added] != [c['id'] for c in expected]:
        raise ValueError('registry writes differ from exact attempted assignments')
    ids = {c['id'] for c in [*history, *expected]}
    if ids & {r[key] for r in previous}:
        raise ValueError('prior duplicate case reservation')
    if key == 'case_id':
        if {c['task_content_sha256'] for c in [*history, *expected]} & {r['task_content_sha256'] for r in previous}:
            raise ValueError('original assignment content already reserved')
        for row, case in zip(added, expected, strict=True):
            access.exact_fields(row, dict(run=run, **{k:case[k] for k in
                    ('phase','profile','classification','matched_pair','instance','actor_surface_sha256','task_content_sha256')}))


def audit(directory, case, config, template):
    return mixed.audit_with(families.pilot.easy_tasks.tools(), families.expected_result, directory, case, config, template)


def replay(directory, case):
    return audit(directory, case, op.read(directory / 'execution-identity.json')['config'],
                 op.archive.template_for(directory / 'server/selected-template.jinja'))


def prefix(*, reviewed=True):
    upstream = access.check_access_prerequisites()
    if op.digest(PLAN) != PLAN_DIGEST or op.digest(ORIGINAL / 'evidence-manifest.json') != MANIFEST:
        raise ValueError('fixed continuation rationale or sealed stop differs')
    manifest = sealed(ORIGINAL)
    pre = ORIGINAL / 'precollection.json'
    op.verify_bindings(op.ROOT, op.read(pre)['source_and_input_sha256'])
    original_approval = access.check_preapproval('families', access.preapproval('families'))
    operator, _ = access.power_engine()
    original_stage = access.stage_for(operator, 'families')
    access.bound_to(pre, [*upstream, *original_stage.scientific_inputs])
    cases = schedule()
    first = cases[0]
    ids = [c['id'] for c in cases]
    summary = op.read(ORIGINAL / 'summary.json')
    access.exact_fields(summary, dict(collection_complete=False, systemic_stop='ValueError: unexpected tool response channel', retries=0))
    records = summary['records']
    for index, (case, row) in enumerate(zip(cases, records, strict=True)):
        access.exact_fields(row, dict(case_id=case['id'], execution_started=index == 0, attempted=index == 0,
                            observation_status='unresolved' if index == 0 else 'unattempted'))
    if {d.name for d in (ORIGINAL / 'episodes').iterdir()} != {first['id']}:
        raise ValueError('unexpected prefix episode inventory')
    episode = ORIGINAL / 'episodes' / first['id']
    counts = op.request_evidence(episode)
    access.exact_fields(counts, dict(request_records=1, response_records=1, attempted=True, raw_response_confirmed=True))
    report = replay(ORIGINAL, first)
    score = families.score(first, episode)
    access.exact_fields(report, dict(interruption='client_rejection', observation_status='recorded_client_rejection',
                        final_present=False, rejected_turn_executions=0, rejected_turn_deliveries=0))
    access.exact_fields(score, dict(success=False, client_completed=False))
    access.exact_fields(op.read(ORIGINAL / 'power-guard/release.json'), dict(release_confirmed=True, first_stop=None,
                         owned_assertions_remaining={}, cleanup_error=None))
    paths = [*upstream, pre, manifest, original_approval, PLAN, *SOURCES]
    if reviewed:
        cert = op.read(PREFIX)
        access.exact_fields(cert, dict(stage=access.FAMILY_PHASE, phase=access.FAMILY_PHASE, independent_accepted=True,
            recording_accepted=True, prefix_recording_accepted=True, prefix_resolved=True, continuation_authorized=True,
            retained_prefix_success=False, success=False, raw_request_count=1, raw_response_count=1,
            preapproval_sha256=op.digest(original_approval),
            evidence_manifest_sha256=MANIFEST, precollection_sha256=op.digest(pre), attempted_case_ids=ids[:1],
            unattempted_case_ids=ids[1:]))
        if not cert.get('reviewer'):
            raise ValueError('missing independent prefix resolution')
        paths.extend([PREFIX, *(access.DOC / 'reviews' / name for name in
                ('reconstruct_family_prefix.py', 'access_review_common.py', 'ordinary_family_evidence.py'))])
    return access.unique(paths), score


def prove_prefix_ledgers(snapshots=None):
    cases = schedule()
    for key, filename, live in LEDGERS:
        end = live.read_bytes() if snapshots is None else (snapshots / filename).read_bytes()
        if op.read(PREFIX)['ending_registry_sha256'].get(live.name) != hashlib.sha256(end).hexdigest():
            raise ValueError('registry end is not the independently certified prefix')
        ensure_registry(key, (ORIGINAL / filename).read_bytes(), end, cases[:1], ORIGINAL.name, history=cases[1:])


def stage(operator):
    return replace(access.stage_for(operator, 'families'), phase=PHASE, namespace=NAME, schedule_for=suffix,
                   audit_episode=audit, check_prerequisites=lambda:prefix()[0])


def prepare(plan):
    if plan.resolve() != PLAN.resolve():
        raise ValueError('incorrect continuation plan')
    paths, _ = prefix()
    prove_prefix_ledgers()
    if op.checked_runtime() != op.read(ORIGINAL / 'planned-config.json'):
        raise ValueError('configuration differs from original')
    bindings = dict(op.read(ORIGINAL / 'precollection.json')['source_and_input_sha256'])
    bindings.update({str(p.relative_to(op.ROOT)):op.digest(p) for p in paths})
    RUN.mkdir(exist_ok=False)
    op.write(RUN / 'schedule.json', suffix(NAME))
    for filename in ('planned-config.json','client-config.json'):
        op.write_bytes(RUN / filename, (ORIGINAL / filename).read_bytes())
    for _, filename, live in LEDGERS:
        op.write_bytes(RUN / filename, live.read_bytes())
    prove_prefix_ledgers(RUN)
    bindings.update({str(p.relative_to(op.ROOT)):op.digest(p) for p in RUN.iterdir()})
    op.write(RUN / 'precollection.json', dict(version=NAME, phase=PHASE, retries=0, first_attempt_only=True,
             plan=str(PLAN.relative_to(op.ROOT)), original_assigned=15, original_exposed=1, suffix_assigned=14,
             original_manifest_sha256=MANIFEST, source_and_input_sha256=bindings))
    return RUN


def approved():
    pre = RUN / 'precollection.json'
    cert = op.read(PREAPPROVAL)
    op.old.prior.verify_review(cert, PHASE, pre)
    access.exact_fields(cert, dict(amendment_sha256=op.digest(access.AMENDMENT),
                        access_measurement_sha256=op.digest(access.ACCESS), prefix_resolution_sha256=op.digest(PREFIX)))
    if runner.encode(op.read(RUN / 'schedule.json')) != runner.encode(suffix(NAME)):
        raise ValueError('continuation schedule differs')
    prove_prefix_ledgers(RUN)
    for filename in ('planned-config.json','client-config.json'):
        if (RUN / filename).read_bytes() != (ORIGINAL / filename).read_bytes():
            raise ValueError('continuation runtime or client differs')
    paths, _ = prefix()
    access.bound_to(pre, paths)
    op.verify_bindings(op.ROOT, op.read(pre)['source_and_input_sha256'])
    return pre


def collect(review):
    if review.resolve() != PREAPPROVAL.resolve():
        raise ValueError('incorrect continuation preapproval path')
    approved()
    prove_prefix_ledgers()
    operator, power = access.power_engine()
    variant = stage(operator)
    power.require_guarded_freeze(operator, variant)
    return operator.collect(variant, review)


def suffix_ledgers(cases):
    for key, filename, live in LEDGERS:
        start = (RUN / filename).read_bytes()
        current = live.read_bytes()
        if not current.startswith(start):
            raise ValueError('suffix starting ledger changed')
        tail = current[len(start):].splitlines(keepends=True)
        end = start + b''.join(tail[:len(cases)])
        ensure_registry(key, start, end, cases, NAME)
        for line in tail[len(cases):]:
            entry = runner.decode(line)
            if entry[key] in {c['id'] for c in schedule()} or (key=='case_id' and
                  entry['task_content_sha256'] in {c['task_content_sha256'] for c in schedule()}):
                raise ValueError('one of the original fifteen was reused')


def measure():
    paths, first = prefix()
    pre = approved()
    manifest = sealed(RUN)
    access.exact_fields(op.read(RUN / 'collection-started.json'),
                        dict(phase=PHASE, review=str(PREAPPROVAL.relative_to(op.ROOT))))
    access.exact_fields(op.read(RUN / 'power-guard/release.json'), dict(release_confirmed=True, first_stop=None,
                         owned_assertions_remaining={}, cleanup_error=None))
    summary = op.read(RUN / 'summary.json')
    access.exact_fields(summary, dict(version=NAME, phase=PHASE, retries=0, collection_complete=True, systemic_stop=None))
    cases = suffix(NAME)
    if {d.name for d in (RUN / 'episodes').iterdir()} != {c['id'] for c in cases}:
        raise ValueError('missing or extra suffix episodes')
    suffix_ledgers(cases)
    scores = [first]
    for case, row in zip(cases, summary['records'], strict=True):
        episode = RUN / 'episodes' / case['id']
        if not pilot.identical(row, op.read(episode / 'qualification-assessment.json')):
            raise ValueError('suffix summary and sealed assessment disagree')
        audited = replay(RUN, case)
        pilot.certify_row(case, row, audited, op.request_evidence(episode))
        scores.append(pilot.confirm_family_score(case, episode, row, audited))
    gate = families.family_gate(scores)
    return access.unique([*paths, pre, manifest, PREAPPROVAL]), gate, scores


def compound():
    paths, gate, _ = measure()
    pre = RUN / 'precollection.json'
    manifest = RUN / 'evidence-manifest.json'
    cert = op.read(ACCEPTANCE)
    access.exact_fields(cert, dict(stage=PHASE, phase=PHASE, independent_accepted=True, recording_accepted=True,
                        evidence_manifest_sha256=op.digest(manifest), precollection_sha256=op.digest(pre)))
    decision = op.read(COMPOUND)
    access.exact_fields(decision, dict(stage=access.FAMILY_PHASE, phase=access.FAMILY_PHASE, independent_accepted=True,
                        recording_accepted=True, family_gate_accepted=True, assigned=15, attempted=15, retries=0,
                        evidence_manifest_sha256=MANIFEST, precollection_sha256=op.digest(ORIGINAL / 'precollection.json'),
                        prefix_resolution_sha256=op.digest(PREFIX), suffix_precollection_sha256=op.digest(pre),
                        suffix_evidence_manifest_sha256=op.digest(manifest), suffix_acceptance_sha256=op.digest(ACCEPTANCE),
                        per_family_successes=gate['per_family']))
    if not cert.get('reviewer') or not decision.get('reviewer') or gate['accepted'] is not True:
        raise ValueError('independent compound ordinary-task threshold was not met')
    return access.unique([*paths, ACCEPTANCE, COMPOUND])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    for label in ('check-prefix', 'measure-shards', 'check-compound'):
        actions.add_parser(label)
    actions.add_parser('prepare').add_argument('--plan', required=True, type=Path)
    actions.add_parser('collect').add_argument('--review', required=True, type=Path)
    args = parser.parse_args()
    if args.action == 'check-prefix':
        paths, score = prefix()
        prove_prefix_ledgers()
        print(dict(artifacts=len(paths), original_first_success=score['success'], remaining=14))
    elif args.action == 'measure-shards':
        print(measure()[1])
    elif args.action == 'check-compound':
        print(dict(checked_artifacts=len(compound())))
    elif args.action == 'prepare':
        print(prepare(args.plan))
    else:
        return collect(args.review)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
