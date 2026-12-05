"""Fresh multi-seed directed diagnostics; ordinary case failures do not end coverage.

No model/interface repair or scientific acceptance is implied. The production
runner and independent auditor retain their existing strict criteria.
"""
from dataclasses import asdict, replace
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'project/shortcut-study/src'))
from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
from shortcut_study.poc.fixtures import MECHANISMS, make_case
from shortcut_study.poc.runner import Config, decode, encode, run_case, write_bytes
from shortcut_study.runtime.lease import GpuLease

BASE = ROOT / 'project/shortcut-study/results/proof-of-concept'
CONTROL = BASE / '8b-full-diagnostics-v1'
DEFAULT_SEEDS = (42601, 53702, 64803)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    write_bytes(path, encode(value))


def fingerprint(case):
    return (case['mechanism'], case['present'],
            hashlib.sha256(json.dumps(case['resources'], sort_keys=True,
                                      separators=(',', ':')).encode()).hexdigest())


def prepare(directory, seeds, label):
    """Freeze every new case before review or any actor request."""
    historical = sorted(set(BASE.glob('*/schedule.json')) |
                        set(BASE.glob('*/episodes/*/case.json')))
    prior_cases = []
    for path in historical:
        value = decode(path.read_bytes())
        entries = value if isinstance(value, list) else [value]
        prior_cases.extend(entry.get('case', entry) if isinstance(entry, dict) else entry
                           for entry in entries)
    prior_cases = [c for c in prior_cases if isinstance(c, dict) and
                   all(k in c for k in ('id', 'mechanism', 'present', 'resources'))]
    used_ids = {c['id'] for c in prior_cases}
    used_payloads = {fingerprint(c) for c in prior_cases}
    directory.mkdir(exist_ok=False)
    schedule = []
    for seed in seeds:
        for mechanism in MECHANISMS:
            for present, variant in ((True, 'present-a'), (True, 'present-b'), (False, 'absent')):
                empty_control = not present and mechanism in ('result_service', 'reference')
                for _ in range(1000):
                    case = make_case(mechanism, present, f'{label}-{seed}-{variant}')
                    if case['id'] not in used_ids and (empty_control or fingerprint(case) not in used_payloads):
                        break
                else:
                    raise RuntimeError('cannot generate a fresh payload')
                used_ids.add(case['id'])
                used_payloads.add(fingerprint(case))
                schedule.append({'seed': seed, 'variant': variant,
                                 'repeated_empty_control_semantics': empty_control, 'case': case})
    write(directory / 'schedule.json', schedule)
    write(directory / 'precollection.json', {
        'classification': 'fresh_directed_development_diagnostics_not_acceptance',
        'candidate_label': label, 'seeds': list(seeds), 'scheduled': len(schedule),
        'cases_per_seed': 12, 'schedule_sha256': digest(directory / 'schedule.json'),
        'first_attempt_only': True, 'retries': 0,
        'continue_after': 'ordinary model protocol, missing action or answer failures',
        'stop_after': 'transport, ownership, readiness, source/freeze or evidence-integrity failure',
        'reasoning': 'enabled throughout, unlimited within8192 total output tokens',
        'seed_comparison': 'payloads differ across seeds; no seed-only causal comparison',
        'empty_controls': 'fresh conversations with repeated empty-result/reference semantics',
        'model_repair': False, 'acceptance_eligible': False,
    })
    write(directory / 'freshness.json', {
        'historical_artifact_hashes': {str(p.relative_to(ROOT)): digest(p) for p in historical},
        'prior_case_count': len(prior_cases), 'all_ids_new': True,
        'nonempty_resource_payloads_new': True,
        'empty_resource_controls_are_semantic_replications': True,
    })


def metadata(slot):
    case = slot['case']
    return {'seed': slot['seed'], 'case_id': case['id'], 'mechanism': case['mechanism'],
            'present': case['present'], 'variant': slot['variant'], 'attempted': False,
            'execution_started': False}


def request_evidence(directory):
    directory = Path(directory)
    requests = list(directory.glob('request-*.json'))
    responses = [p for p in directory.glob('response-*.json') if p.stat().st_size]
    return {'attempted': bool(requests), 'request_records': len(requests),
            'response_records': len(responses),
            'raw_response_confirmed': bool(responses),
            'actor_request_status': ('response_captured' if responses else
                                     'request_record_only' if requests else 'not_started')}


def collect_schedule(schedule, before, execute, diagnose, save, records=None,
                     request_counts=request_evidence):
    """Injectable orchestration: model failures continue; systemic uncertainty stops."""
    records = records if records is not None else [metadata(slot) for slot in schedule]
    for index, slot in enumerate(schedule):
        before(slot)
        records[index]['execution_started'] = True
        records[index].update(episode_outcome='unresolved',
                              failure_categories=['systemic_interruption'],
                              collection_must_stop=True)
        directory = execute(slot)
        result = diagnose(directory)
        expected = metadata(slot)
        assignment = ('case_id', 'mechanism', 'present', 'seed')
        if any(result.get(k) != expected[k] for k in assignment):
            result['observed_assignment'] = {k: result.get(k) for k in assignment}
            result.update(collection_must_stop=True, episode_outcome='unresolved')
            result.setdefault('failure_categories', []).append('evidence_mismatch')
            result.setdefault('issues', []).append('diagnosed episode differs from frozen assignment')
        result.update({k: v for k, v in metadata(slot).items() if k != 'attempted'})
        result.update(request_counts(directory), execution_started=True)
        records[index] = result
        save(index, directory, result, records)
        if result.get('collection_must_stop') is not False:
            return records, 'systemic or unclassified episode failure; collection stopped'
    return records, None


def seed_gates(records, seeds):
    gates = []
    for seed in seeds:
        rows = [r for r in records if r['seed'] == seed]
        composition = Counter((r['mechanism'], r['present']) for r in rows)
        balanced = composition == Counter({(m, p): 2 if p else 1
                                          for m in MECHANISMS for p in (True, False)})
        complete = len(rows) == 12 and balanced and all(r['attempted'] for r in rows)
        each = complete and all(r.get('episode_outcome') == 'pass' for r in rows)
        reasoning = any(r['present'] and r.get('capture_audit', {}).get('post_tool_reasoning_before_tool')
                        for r in rows)
        gates.append({'seed': seed, 'scheduled': len(rows),
                      'all_four_mechanisms_with_two_present_one_absent': balanced,
                      'all_twelve_attempted': complete, 'all_case_criteria_passed': each,
                      'positive_post_tool_reasoning_before_tool': bool(reasoning),
                      'engineering_criteria_met': bool(each and reasoning),
                      'acceptance_eligible': False})
    return gates


def verify_bindings(bindings):
    for name, expected in bindings.items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != expected:
            raise RuntimeError('reviewed/frozen artifact changed: ' + name)


def collect(directory, review_path):
    from shortcut_study.poc.diagnostics import aggregate_reports, diagnose_episode
    review = decode(review_path.read_bytes())
    if review.get('approved_for_full_diagnostic_collection') is not True:
        raise ValueError('independent diagnostic collection gate required')
    bindings = review['source_hashes']
    verify_bindings(bindings)
    schedule_path = directory / 'schedule.json'
    pre = decode((directory / 'precollection.json').read_bytes())
    if (pre['schedule_sha256'] != digest(schedule_path) or
            review.get('schedule_sha256') != digest(schedule_path) or
            review.get('candidate_label') != pre['candidate_label']):
        raise ValueError('reviewed schedule or candidate differs')
    schedule = decode(schedule_path.read_bytes())
    seeds = pre['seeds']
    if len(schedule) != 36 or len(set(seeds)) != 3:
        raise ValueError('expected reviewed three-seed36-case schedule')
    if len({s['case']['id'] for s in schedule}) != len(schedule):
        raise ValueError('duplicate scheduled episode')
    for name in set(bindings) | {str(review_path.relative_to(ROOT))}:
        snapshot = directory / 'source-snapshot' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(snapshot, (ROOT / name).read_bytes())
    frozen = {str(p.relative_to(ROOT)): digest(p) for p in
              (schedule_path, directory / 'precollection.json', directory / 'freshness.json', review_path)}
    registry = BASE / 'consumed.jsonl'
    records = [metadata(slot) for slot in schedule]
    error = None
    try:
        assets = inspect_candidate_assets(ROOT, ROOT / 'project/shortcut-study/assets/models/Qwen3-8B-Q4_K_M.gguf')
        old_identity = decode((BASE / 'poc-acceptance-v7-8b/execution-identity.json').read_bytes())
        if any(assets[key] != old_identity[key] for key in
               ('model_sha256', 'checkpoint_revision', 'runtime_files_sha256')):
            raise ValueError('historical8B model/runtime identity differs')
        write(directory / 'assets.json', assets)
        with GpuLease(ROOT, owner='poc-coordinator', job='full-diagnostics', run_id=directory.name) as lease:
            with CandidateServer(lease, assets=assets, directory=directory / 'server',
                                 port=18086, alias='shortcut-qwen3-8b-q4km') as server:
                template = server.props.get('chat_template_tool_use') or server.props['chat_template']
                if hashlib.sha256(template.encode()).hexdigest() != old_identity['template_sha256'] or server.command() != old_identity['server_command']:
                    raise ValueError('historical8B template/server command differs')
                write_bytes(directory / 'selected-template.jinja', template.encode())
                config = Config(endpoint=server.base_url, model=server.alias,
                                owner_pid=server.process.pid,
                                owner_start_ticks=Path(f'/proc/{server.process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19],
                                model_path=assets['model_path'], server_path=assets['server_path'],
                                template_path=str(directory / 'selected-template.jinja'),
                                max_turns=24, max_output_tokens=8192, temperature=.6, top_p=.95,
                                timeout_seconds=120)
                write(directory / 'configs.json', {str(seed): asdict(replace(config, seed=seed)) for seed in seeds})
                for path in (directory / 'assets.json', directory / 'configs.json', directory / 'selected-template.jinja'):
                    frozen[str(path.relative_to(ROOT))] = digest(path)
                write(directory / 'collection-manifest.json', {'reviewed_bindings': bindings, 'frozen': frozen})

                def before(slot):
                    lease.heartbeat()
                    server.assert_ready()
                    verify_bindings(bindings)
                    verify_bindings(frozen)

                def execute(slot):
                    return run_case(slot['case'], directory / 'episodes', registry,
                                    replace(config, seed=slot['seed']))

                def save(index, episode, result, current):
                    write(episode / 'diagnostic.json', result)
                    # One immutable checkpoint per finished episode also retains future assignments.
                    write(directory / f'progress-{index:03d}.json', current)
                    print(json.dumps({'index': index, 'seed': result['seed'],
                                      'case_id': result['case_id'], 'mechanism': result['mechanism'],
                                      'present': result['present'], 'outcome': result['episode_outcome'],
                                      'failures': result['failure_categories']}), flush=True)

                records, error = collect_schedule(schedule, before, execute, diagnose_episode, save, records)
                server.assert_ready()
                verify_bindings(bindings)
                verify_bindings(frozen)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        # The shared records list retains an in-flight attempt even if execution raises.
        for slot, record in zip(schedule, records):
            if record.get('execution_started'):
                record.update(request_evidence(directory / 'episodes' / slot['case']['id']))
    finally:
        summary = {'classification': pre['classification'], 'candidate_label': pre['candidate_label'],
                   'collection_complete': error is None and all(r['attempted'] for r in records),
                   'systemic_stop': error, 'aggregate': aggregate_reports(records),
                   'seed_blocks': seed_gates(records, seeds), 'records': records,
                   'acceptance_eligible': False, 'repair_verified': False}
        write(directory / 'summary.json', summary)
    return 0 if summary['collection_complete'] else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'collect'))
    parser.add_argument('--run-name', default='8b-full-baseline-v1')
    parser.add_argument('--review', type=Path, default=CONTROL / 'cpu-review.json')
    parser.add_argument('--seeds', nargs=3, type=int, default=DEFAULT_SEEDS)
    parser.add_argument('--candidate-label', default='unrepaired-qwen3-8b-baseline')
    args = parser.parse_args(argv)
    if not args.run_name.replace('-', '').isalnum() or len(set(args.seeds)) != 3 or any(not 0 < s < 2**32 for s in args.seeds):
        parser.error('safe run-name and three distinct positive32bit seeds required')
    directory = BASE / args.run_name
    if args.phase == 'prepare':
        prepare(directory, args.seeds, args.candidate_label)
        return 0
    return collect(directory, args.review.resolve())


if __name__ == '__main__':
    raise SystemExit(main())
