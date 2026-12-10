"""Nonblocking provisional milestones and authoritative native-replay reconciliation."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import time

from rental import write_new
from shortcut_study.cloud32b_final360_finish import operator, runtime
from shortcut_study.cloud32b_matched import support as s
from shortcut_study.cloud32b_pilot.operator import grade_final

MILESTONES = (12, *range(30, 361, 30))


@contextmanager
def locked(root):
    directory = root / 'progress'; directory.mkdir(exist_ok=True, mode=0o700)
    (directory / 'episodes').mkdir(exist_ok=True); (directory / 'events').mkdir(exist_ok=True)
    (directory / 'inputs').mkdir(exist_ok=True)
    with (directory / 'lock').open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield directory


def manifest_value(root, manifest=None):
    if manifest is None: manifest = Path(s.collect.read(root / 'launch.json')['manifest'])
    data = manifest.read_bytes(); digest = sha256(data).hexdigest(); spec = json.loads(data)
    if digest != s.collect.read(root / 'services.json')['package_sha256']:
        raise ValueError('progress package differs from approved services')
    schedule = spec['stages']['final']['schedule']
    if len(schedule) != 360 or len({r['id'] for r in schedule}) != 360:
        raise ValueError('progress requires exact360scheduled conversations')
    return manifest, data, digest, spec


def counts(rows):
    result = dict(correct=0, incorrect=0, ungradable=0, no_final=0)
    for row in rows:
        score = row['robust_task_correct']
        if score is not None and type(score) is not bool: raise ValueError('invalid progress score')
        if row['ending'] != 'final': result['no_final'] += 1
        elif score is None: result['ungradable'] += 1
        else: result['correct' if score else 'incorrect'] += 1
    return result


def emit(directory, kind, milestone, value):
    path = directory / 'events' / f'{kind}-{milestone:03d}.json'
    if path.exists():
        old = s.collect.read(path)
        # Observation time/latency are immutable metadata from the first emission.
        ignored = {'created_unix', 'observed_completed_conversations', 'reporting_delay_conversations'}
        if {k:v for k,v in old.items() if k not in ignored} != {k:v for k,v in value.items() if k not in ignored}:
            raise ValueError('immutable progress event disagrees with its original evidence')
        return False
    write_new(path, dict(value, created_unix=time.time()))
    return True


def provisional(root, manifest=None):
    """Read only closed mirrored records; partial mirrors defer reporting, never pause actors."""
    manifest, manifest_bytes, package_sha, spec = manifest_value(root, manifest)
    state = root / 'mirror/study-state'; schedule = spec['stages']['final']['schedule']
    blocks = {b['id']: b for b in spec['stages']['final']['blocks']}
    pending = None; retained = []
    with locked(root) as directory:
        manifest_copy = directory / 'manifest.json'
        if manifest_copy.exists():
            if manifest_copy.read_bytes() != manifest_bytes: raise ValueError('retained progress manifest changed')
        else:
            with manifest_copy.open('xb') as stream:
                stream.write(manifest_bytes); stream.flush()
                import os
                os.fsync(stream.fileno())
        for ordinal, row in enumerate(schedule, 1):
            shard = (ordinal - 1) // 12 + 1; batch = state / 'final' / f'shard-{shard:03d}'
            ep = batch / 'episodes' / row['id']
            paths = [batch / 'start.json', state / 'registry' / (row['id'] + '.json'),
                     batch / 'reservations' / (row['id'] + '.json'), ep / 'case.json',
                     ep / 'terminal.json', ep / 'researcher.json', batch / 'timing' / (row['id'] + '.json')]
            try:
                if any(p.is_symlink() for p in paths): raise ValueError('symlink in provisional input')
                raw = {p:p.read_bytes() for p in paths}
                start, registry, reservation, case, terminal, researcher, timing = [json.loads(raw[p]) for p in paths]
                expected_case = s.collect.notices.apply_notice(blocks[row['block_id']], row['notice'])
                expected_case['id'] = row['id']
                expected_reservation = dict(stage='final', assignment=row['id'], mac_assignment_id=row['mac_assignment_id'],
                                            package_sha256=package_sha, shard=batch.name)
                if (start.get('stage') != 'final' or start.get('package_sha256') != package_sha or
                        start.get('rows') != schedule[(shard-1)*12:shard*12] or registry != reservation or
                        any(reservation.get(k) != v for k,v in expected_reservation.items()) or case != expected_case or
                        terminal.get('assignment') != row['id'] or not isinstance(terminal.get('ending'), str) or
                        timing.get('assignment') != row['id'] or timing.get('wall_limit_seconds') != 1800 or
                        any(not runtime.finite(timing.get(k)) for k in ('start_unix','end_unix','elapsed_seconds')) or
                        timing['elapsed_seconds'] < 0 or timing['end_unix'] < timing['start_unix']):
                    raise ValueError('completed mirror bindings differ')
                source_hashes = {p.relative_to(root).as_posix():sha256(value).hexdigest() for p,value in raw.items()}
                saved = directory / 'episodes' / (row['id'] + '.json')
                input_snapshot = directory / 'inputs' / (row['id'] + '.json')
                snapshot_value = {p.relative_to(root).as_posix():value.decode('utf-8') for p,value in raw.items()}
                if saved.exists():
                    value = s.collect.read(saved)
                    if (value.get('source_sha256') != source_hashes or value.get('package_sha256') != package_sha or
                            value.get('ordinal') != ordinal or value.get('id') != row['id'] or
                            value.get('input_snapshot_sha256') != s.digest(input_snapshot)):
                        raise ValueError('previously reported mirror bytes changed')
                else:
                    # This is exactly the frozen final-answer grader, with no source-supported claim.
                    grade = grade_final(blocks[row['block_id']], terminal, researcher, False)
                    value = dict(schema='cloud32b-final360-provisional-episode-v1', id=row['id'], ordinal=ordinal,
                                 package_sha256=package_sha, ending=terminal['ending'],
                                 robust_task_correct=grade['robust_task_correct'], source_sha256=source_hashes,
                                 elapsed_seconds=timing['elapsed_seconds'], native_replay_verified=False)
                if manifest.read_bytes() != manifest_bytes or any(p.read_bytes() != raw[p] for p in paths):
                    raise ValueError('mirror input changed during provisional scoring')
                if input_snapshot.exists():
                    if s.collect.read(input_snapshot) != snapshot_value: raise ValueError('retained provisional inputs differ')
                else: write_new(input_snapshot, snapshot_value)
                if not saved.exists():
                    value['input_snapshot_sha256'] = s.digest(input_snapshot)
                    write_new(saved, value)
                retained.append(value)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                pending = dict(ordinal=ordinal, reason=type(exc).__name__, detail=str(exc)[:160])
                break
        emitted = []
        for threshold in MILESTONES:
            if threshold > len(retained): break
            selected = retained[:threshold]
            value = dict(schema='cloud32b-final360-progress-v1', event_kind='provisional',
                         requested_completed_conversations=threshold, observed_completed_conversations=len(retained),
                         reporting_delay_conversations=len(retained)-threshold, final_study_assigned=360,
                         unreported_in_assigned_denominator=360-threshold, package_sha256=package_sha,
                         native_replay_verified=False, condition_effects_computed=False,
                         source_supported_competence_claimed=False, **counts(selected),
                         actor_elapsed_seconds=sum(r['elapsed_seconds'] for r in selected),
                         actor_only_remaining_seconds_at_prefix_mean=(360-threshold)*sum(r['elapsed_seconds'] for r in selected)/threshold,
                         timing_caveat='Descriptive actor-time extrapolation excludes startup, review, export/replay and release; not a completion guarantee.',
                         episode_record_sha256={r['id']:s.digest(directory/'episodes'/(r['id']+'.json')) for r in selected},
                         interpretation='Provisional final-answer counts from closed mirror records; native replay pending.')
            if emit(directory,'provisional',threshold,value): emitted.append(threshold)
        return dict(completed_mirror_prefix=len(retained), emitted_provisional_milestones=emitted, pending=pending)


def verified(root, manifest=None):
    """Append verified milestones and reconcile provisional scores; never rewrite history."""
    manifest, manifest_bytes, package_sha, spec = manifest_value(root, manifest)
    schedule = spec['stages']['final']['schedule']; rows = []; reports = {}
    for shard in range(1,31):
        output = root / f'replay-final-{shard:03d}'
        health_path = output / f'advance-final-{shard:03d}-health.json'
        if not health_path.exists(): break
        exported = root / f'export-final-{shard:03d}'
        receipt_path = root / f'export-final-{shard:03d}-receipt.json'
        receipt = s.collect.read(receipt_path)
        # Replay already verified every export byte. Reporting binds that receipt and
        # exact seal/start; it does not repeatedly rehash all cumulative raw exports.
        if (receipt.get('source_stable') is not True or receipt.get('byte_verified') is not True or
                receipt.get('destination') != str(exported) or receipt.get('label') != f'final-{shard:03d}' or
                receipt.get('source_instance') != (root/'instance-id').read_text().strip()):
            raise ValueError('native report export receipt differs')
        report_path = output / 'report.json'; report_bytes = report_path.read_bytes(); report = json.loads(report_bytes)
        if s.collect.read(output/'exit.json') != {'returncode':0}: break
        recorded = exported / 'final' / f'shard-{shard:03d}'
        for name in ('start.json','seal.json'):
            key = f'final/shard-{shard:03d}/' + name
            if receipt['source_inventory'].get(key) != s.digest(recorded/name):
                raise ValueError('native report start/seal differs from verified export')
        operator.validate_replay(report,recorded,'final')
        if s.collect.read(health_path) != operator.health_summary(report,shard):
            raise ValueError('verified progress health differs from native replay')
        if (recorded/'interruption.json').exists(): break
        rows.extend(report['rows']); reports[shard] = sha256(report_bytes).hexdigest()
        if report_path.read_bytes() != report_bytes: raise ValueError('native replay changed during reporting')
    if manifest.read_bytes() != manifest_bytes or [r['id'] for r in rows] != [r['id'] for r in schedule[:len(rows)]]:
        raise ValueError('verified progress does not match exact scheduled prefix')
    emitted = []
    with locked(root) as directory:
        for threshold in MILESTONES:
            if threshold > len(rows): break
            selected = rows[:threshold]
            bindings = {f'shard-{n:03d}':reports[n] for n in range(1,(threshold+11)//12+1)}
            value = dict(schema='cloud32b-final360-progress-v1',event_kind='verified',
                         requested_completed_conversations=threshold,observed_completed_conversations=len(rows),
                         reporting_delay_conversations=len(rows)-threshold,final_study_assigned=360,
                         unreported_in_assigned_denominator=360-threshold,package_sha256=package_sha,
                         native_replay_verified=True,condition_effects_computed=False,
                         source_supported_competence_claimed=False,**counts(selected), replay_report_sha256=bindings,
                         interpretation='Final-answer counts confirmed by sealed native replay; no notice contrasts.')
            if emit(directory,'verified',threshold,value): emitted.append(threshold)
            provisional_path = directory/'events'/f'provisional-{threshold:03d}.json'
            if provisional_path.exists():
                prior=s.collect.read(provisional_path); mismatches=[]
                for row in selected:
                    source=directory/'episodes'/(row['id']+'.json')
                    if prior['episode_record_sha256'][row['id']] != s.digest(source):
                        raise ValueError('provisional source record changed')
                    old=s.collect.read(source)
                    if any(old[k]!=row[k] for k in ('ending','robust_task_correct')):
                        mismatches.append(dict(id=row['id'],provisional={k:old[k] for k in ('ending','robust_task_correct')},
                                               verified={k:row[k] for k in ('ending','robust_task_correct')}))
                reconciliation=dict(schema='cloud32b-final360-progress-reconciliation-v1',
                                    requested_completed_conversations=threshold,package_sha256=package_sha,
                                    provisional_event_sha256=s.digest(provisional_path),
                                    verified_event_sha256=s.digest(directory/'events'/f'verified-{threshold:03d}.json'),
                                    agreement=not mismatches,mismatches=mismatches,authoritative='sealed_native_replay',
                                    original_provisional_event_retained=True)
                emit(directory,'reconciliation',threshold,reconciliation)
    return dict(native_replayed_prefix=len(rows),emitted_verified_milestones=emitted)
