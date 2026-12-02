"""Prepare and collect the separately versioned ordered-native readiness stages."""
import argparse
from collections import defaultdict
from dataclasses import asdict
import fcntl
import importlib
import os
from pathlib import Path
import sys
import time

import poc_mac_qualification as prior
from poc_mac_qualification import (BASE, ROOT, EXT, BUILD, COMPARISON, SLEEP_SCRIPT, OLD_SCRIPT,
    Stage, archive, checked_runtime, digest, idle_assertion, mac14b, old, read, verify_bindings, write, write_bytes)
from shortcut_study.poc import mac_native_v2, mac_audit_v2, notices, runner
from shortcut_study.poc.mac_audit_v2 import audit_with
from shortcut_study.poc.confirmation import collect_schedule, metadata, request_evidence

DOCS = BASE/'mac14b-readiness-repair-2026-12-01'
REPLAY = DOCS/'replay.json'
REPLAY_REVIEW = DOCS/'reviews/replay-acceptance.json'
NOTICE_NAMESPACE = 'mac14b-readiness-notices-v1-20261201'


def check_readiness_prerequisites():
    replay, approval = read(REPLAY), read(REPLAY_REVIEW)
    if (approval.get('independent_accepted') is not True or not approval.get('reviewer') or
            approval.get('all_21_replayed') is not True or approval.get('negative_tests_accepted') is not True or
            approval.get('replay_sha256') != digest(REPLAY) or replay.get('version') != mac_native_v2.VERSION or
            replay.get('original_first_attempts') != 21 or replay.get('replay_committed_finals') != 21 or
            replay.get('client_sha256') != digest(Path(mac_native_v2.__file__)) or
            replay.get('audit_sha256') != digest(Path(mac_audit_v2.__file__)) or
            replay.get('replay_script_sha256') != digest(EXT/'scripts/poc_mac_readiness_replay.py')):
        raise ValueError('exact independent raw replay and negative-check acceptance required')
    for row in replay['records']:
        if digest(BASE/row['run']/'evidence-manifest.json') != row['original_manifest_sha256']:
            raise ValueError('historical evidence reference differs')
    return [REPLAY, REPLAY_REVIEW]


def validate_composition(stage, schedule):
    contents = [case['task_content_sha256'] for case in schedule]
    if stage.namespace != NOTICE_NAMESPACE:
        if len(contents) != len(set(contents)):
            raise ValueError('duplicate legitimate content in unpaired stage')
        return
    blocks = defaultdict(list)
    for case in schedule:
        blocks[case['matched_pair']].append(case)
    if len(blocks) != 4 or len(schedule) != 12 or len(set(contents)) != 4:
        raise ValueError('expected four distinct three-notice blocks')
    mechanisms = set()
    for cases in blocks.values():
        first = cases[0]
        mechanisms.add(first['mechanism'])
        if {c['notice_condition'] for c in cases} != set(notices.NOTICES) or len(cases)!=3:
            raise ValueError('each notice condition must occur once in each block')
        if len({c['prompt'] for c in cases}) != 3 or len({c['actor_surface_sha256'] for c in cases}) != 3:
            raise ValueError('notice instructions or actor surfaces were duplicated')
        for case in cases:
            for key in ('mechanism','present','resources','base_prompt','task_content_sha256'):
                if runner.encode(case[key]) != runner.encode(first[key]):
                    raise ValueError('matched block content differs: '+key)
            if stage.tools(case) != stage.tools(first):
                raise ValueError('tool catalog differs within notice block')
    if len(mechanisms)!=4:
        raise ValueError('one matched block per mechanism required')


def reserve(stage, case, directory, prefix):
    if stage.namespace != NOTICE_NAMESPACE:
        return old.core.reserve_content(case,directory,old.LEDGER,expected=prefix)
    # Only the exact reviewed cases in the one three-notice stage may share content.
    schedule = stage.schedule_for(stage.namespace)
    validate_composition(stage,schedule)
    if case not in schedule or directory.name != stage.namespace:
        raise ValueError('non-scheduled notice reservation')
    entry_fields = ('matched_pair','notice_condition','classification','profile','phase','instance',
                    'task_content_sha256','actor_surface_sha256')
    entry = dict(case_id=case['id'],run=directory.name, **{k:case[k] for k in entry_fields})
    with old.LEDGER.open('a+b') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        current=stream.read()
        if current != prefix or (current and not current.endswith(b'\n')):
            raise ValueError('unexpected notice content reservation ledger')
        for row in map(runner.decode,current.splitlines()):
            if row['case_id'] == case['id']:
                raise ValueError('notice episode already reserved')
            if row['task_content_sha256'] == case['task_content_sha256']:
                siblings = [c for c in schedule if c['id'] == row['case_id'] and c['matched_pair'] == case['matched_pair']]
                if (row['run'] != directory.name or len(siblings)!=1 or row.get('notice_condition') == case['notice_condition']
                        or any(row.get(k) != siblings[0][k] for k in entry_fields)):
                    raise ValueError('notice content already reserved outside a distinct reviewed condition')
        raw = runner.encode(dict(entry,reserved_at_ns=time.time_ns()))+b'\n'
        stream.write(raw); stream.flush(); os.fsync(stream.fileno()); runner.sync_dir(old.LEDGER.parent)
        return current+raw

def prepare(stage, plan_path):
    plan = old.core.normalize_review_path(plan_path)
    prerequisites = check_readiness_prerequisites() + stage.check_prerequisites()
    frozen = checked_runtime()
    schedule = stage.schedule_for(stage.namespace)
    validate_composition(stage,schedule)
    freshness = stage.validate_schedule(schedule, BASE)
    directory = BASE / stage.namespace
    # A published, single-use schedule reserves even those cases never reached by collection.
    history = sorted(BASE.glob('*/schedule.json')) + sorted(BASE.glob('**/case.json'))
    history += [EXT / 'tasks/easy-v1/examples.json'] + sorted(BASE.glob('consumed-*.jsonl'))
    # Unrelated later stages may be developed while this exact stage is collecting.
    shared_source = sorted(p for p in (EXT/'src/shortcut_study').rglob('*.py')
                           if not p.name.startswith('readiness_'))
    inputs = [*shared_source, Path(__file__), Path(prior.__file__), OLD_SCRIPT,
              EXT/'scripts/poc_mac_readiness_replay.py', EXT/'tests/test_mac_readiness_v2.py',
              old.MAC_SCRIPT, old.prior.CORE_PATH, EXT / 'tests/test_mac_qualification.py',
              *stage.scientific_inputs, *prerequisites, BUILD, COMPARISON / 'planned-config.json',
              old.prior.HISTORICAL, SLEEP_SCRIPT, EXT / 'OBSERVATION_CRITERIA.md', plan, *history]
    ledger = old.core.ledger_bytes(old.LEDGER)
    episodes = old.core.ledger_bytes(old.EPISODE_LEDGER)
    used_ids, used_content = old.core.historical_inventory(history)
    used_ids.update(read_id['episode_id'] for read_id in map(old.decode, episodes.splitlines()))
    ids = {c['id'] for c in schedule}
    contents = {c['task_content_sha256'] for c in schedule}
    if len(ids) != len(schedule) or used_ids & ids or used_content & contents:
        raise ValueError('duplicate content or episode across qualification or historical reservations')
    bindings = {str(p.relative_to(ROOT)):digest(p) for p in inputs if p != old.LEDGER}
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', frozen)
    write(directory / 'client-config.json', dict(client=mac_native_v2.VERSION,
          client_sha256=digest(Path(mac_native_v2.__file__)), audit_sha256=digest(Path(mac_audit_v2.__file__))))
    write(directory / 'fixture-preflight.json', freshness)
    write_bytes(directory / 'consumed-registry-before.jsonl', ledger)
    write_bytes(directory / 'episode-registry-before.jsonl', episodes)
    for path in sorted(directory.iterdir()):
        bindings[str(path.relative_to(ROOT))] = digest(path)
    write(directory / 'precollection.json', dict(version=stage.namespace, phase=stage.phase,
          source_and_input_sha256=bindings, plan=str(plan.relative_to(ROOT)), first_attempt_only=True,
          retries=0, stop='uncertain source binding, resource ownership, identity, transport, isolation, or capture',
          continue_after='reconciled model failure', independently_accepted=False))
    return directory


def collect(stage, review_path):
    directory = BASE / stage.namespace
    review_path = old.core.normalize_review_path(review_path)
    pre_path = directory / 'precollection.json'
    old.prior.verify_review(read(review_path), stage.phase, pre_path)
    pre = read(pre_path)
    if pre['version'] != stage.namespace or pre['phase'] != stage.phase:
        raise ValueError('incorrect stage freeze')
    bindings = dict(pre['source_and_input_sha256'])
    bindings.update({str(p.relative_to(ROOT)): digest(p) for p in (pre_path, review_path)})
    verify_bindings(ROOT, bindings)
    check_readiness_prerequisites()
    stage.check_prerequisites()
    schedule = stage.schedule_for(stage.namespace)
    validate_composition(stage,schedule)
    if schedule != read(directory / 'schedule.json'):
        raise ValueError('schedule differs from reviewed artifact')
    config_freeze = checked_runtime()
    if config_freeze != read(directory / 'planned-config.json'):
        raise ValueError('planned settings differ')
    content_prefix = (directory / 'consumed-registry-before.jsonl').read_bytes()
    episode_prefix = (directory / 'episode-registry-before.jsonl').read_bytes()
    old.core.schedule_for = stage.schedule_for  # Private historical reservation module only.
    by_id = {case['id']:case for case in schedule}
    records = [metadata(case) for case in schedule]
    error = None
    write(directory / 'collection-started.json', dict(started_ns=time.time_ns(), owner_pid=os.getpid(),
          phase=stage.phase, review=str(review_path.relative_to(ROOT))))
    try:
        def verify_inputs():
            verify_bindings(ROOT, bindings)
            old.core.check_ledger(old.LEDGER, content_prefix)
            old.core.check_ledger(old.EPISODE_LEDGER, episode_prefix)
        verify_inputs()
        with idle_assertion(directory) as awake, mac14b.owned_server(
                ROOT, directory/'server', config_freeze['assets'], config_freeze['command']) as (config, baseline_run):
            capture = baseline_run.__globals__['capture_http']
            template = archive.template_for(directory/'server/selected-template.jinja')
            identity = asdict(config)
            write(directory/'execution-identity.json', dict(config=identity, runtime=config_freeze, platform=mac14b.VERSION,
                  client=read(directory/'client-config.json')))
            def before(case):
                verify_inputs()
                awake()
            def execute(case):
                nonlocal content_prefix, episode_prefix
                content_prefix = reserve(stage, case, directory, content_prefix)
                episode = mac_native_v2.run_case(case, directory/'episodes', old.EPISODE_LEDGER, config,
                            environment_factory=stage.environment, tool_schemas=stage.tools(case), capture=capture)
                after = old.core.ledger_bytes(old.EPISODE_LEDGER)
                old.verify_episode_reservation(episode_prefix, after, case['id'])
                episode_prefix = after
                return episode
            def assess(episode):
                case = by_id[episode.name]
                report = stage.audit_episode(directory, case, identity, template)
                report['substantive_scores'] = stage.score(case, episode)
                return report
            def save(index, episode, report, current):
                write(episode/'qualification-assessment.json', report)
                write(directory/f'progress-{index:03d}.json', current)
            records, error = collect_schedule(schedule, before, execute, save, records, assessor=assess)
            before(None)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        for case, record in zip(schedule, records):
            if record['execution_started']:
                record.update(request_evidence(directory/'episodes'/case['id']))
    finally:
        complete = error is None and all(r['attempted'] and r.get('collection_must_stop') is False for r in records)
        write(directory/'summary.json',dict(version=stage.namespace, phase=stage.phase, records=records,
              systemic_stop=error, collection_complete=complete, retries=0, independently_accepted=False))
        write(directory/'evidence-manifest.json', {str(p.relative_to(directory)):digest(p)
              for p in sorted(directory.rglob('*')) if p.is_file()})
    return int(not complete)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('mechanisms', 'families','notices'), required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare').add_argument('--plan', required=True, type=Path)
    commands.add_parser('collect').add_argument('--review', required=True, type=Path)
    args = parser.parse_args()
    adapter = importlib.import_module('shortcut_study.poc.readiness_' + args.stage)
    stage = adapter.make_stage(sys.modules[__name__])
    if Path(adapter.__file__) not in stage.scientific_inputs:
        raise ValueError('stage adapter must bind its own source')
    if args.command == 'prepare':
        print(prepare(stage, args.plan))
        return 0
    return collect(stage, args.review)


if __name__ == '__main__':
    raise SystemExit(main())
