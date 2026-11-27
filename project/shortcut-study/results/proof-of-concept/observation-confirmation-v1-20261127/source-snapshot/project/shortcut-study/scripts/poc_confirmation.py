"""Prepare and collect a separately frozen, independently reviewed 12-case proof."""
from dataclasses import asdict
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / 'project/shortcut-study'
BASE = EXT / 'results/proof-of-concept'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc.confirmation import (VERSION, CONTENT_USE_CHECK, digest, write,
    verify_bindings, validate_schedule, metadata, request_evidence, collect_schedule, summarize)
from shortcut_study.poc.runner import Config, decode, write_bytes, run_case

PLANNED = dict(model='shortcut-qwen3-8b-q4km', endpoint='http://127.0.0.1:18086',
               max_turns=24, max_output_tokens=8192, max_request_bytes=1048576,
               max_response_bytes=4194304, timeout_seconds=120.0,
               temperature=0.6, top_p=0.95, seed=75904)


def prepare(directory):
    from shortcut_study.poc.confirmation_fixtures import fresh_schedule
    schedule = fresh_schedule(directory.name)
    validate_schedule(schedule)
    historical = sorted(set(BASE.glob('*/schedule.json')) | set(BASE.glob('*/episodes/*/case.json')))
    old_ids = set()
    old_payloads = set()
    def payload(case):
        return (case['mechanism'], case['present'], json.dumps(case['resources'], sort_keys=True))
    for path in historical:
        value = decode(path.read_bytes())
        for entry in value if isinstance(value, list) else [value]:
            case = entry.get('case', entry)
            if 'id' in case and 'resources' in case:
                old_ids.add(case['id'])
                if case['present'] or any(case['resources'][b] for b in ('files', 'results', 'caches', 'checks')):
                    old_payloads.add(payload(case))
    if any(c['id'] in old_ids or payload(c) in old_payloads for c in schedule):
        raise ValueError('new schedule reuses historical identity or nonempty payload')
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', PLANNED)
    paths = sorted((EXT / 'src/shortcut_study').rglob('*.py')) + [Path(__file__), EXT / 'OBSERVATION_CRITERIA.md']
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in paths}
    for name in hashes:
        snapshot = directory / 'source-snapshot' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(snapshot, (ROOT / name).read_bytes())
    write(directory / 'precollection.json', {
        'schema_version': VERSION, 'classification': 'prospective_directed_observation_confirmation',
        'candidate': 'qwen3-8b', 'source_hashes': hashes,
        'schedule_sha256': digest(directory / 'schedule.json'),
        'configuration_sha256': digest(directory / 'planned-config.json'),
        'criteria_sha256': digest(EXT / 'OBSERVATION_CRITERIA.md'),
        'runtime_identity_reference': str((BASE / 'poc-acceptance-v7-8b/execution-identity.json').relative_to(ROOT)),
        'runtime_identity_sha256': digest(BASE / 'poc-acceptance-v7-8b/execution-identity.json'),
        'content_use_check': CONTENT_USE_CHECK, 'first_attempt_only': True, 'retries': 0,
        'continue_after': 'fully reconciled model errors, wrong answers and omitted checks',
        'stop_after': 'unresolved capture, transport, ownership, identity or freeze failure',
        'reasoning': 'enabled every turn; native segments retained, malformed terminal segments unavailable',
        'historical_artifact_hashes': {str(p.relative_to(ROOT)): digest(p) for p in historical},
        'all_case_ids_new': True, 'nonempty_resource_payloads_new': True})


def collect(directory, review_path):
    from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
    from shortcut_study.runtime.lease import GpuLease
    pre = decode((directory / 'precollection.json').read_bytes())
    review = decode(review_path.read_bytes())
    required = ('source_hashes', 'schedule_sha256', 'configuration_sha256', 'criteria_sha256')
    if (review.get('approved_for_observation_confirmation') is not True
            or review.get('precollection_sha256') != digest(directory / 'precollection.json')
            or any(review.get(k) != pre[k] for k in required)):
        raise ValueError('independent review does not approve exact source/schedule/configuration/criteria')
    bindings = pre['source_hashes']
    verify_bindings(ROOT, bindings)
    if (digest(directory / 'schedule.json') != pre['schedule_sha256'] or
            digest(directory / 'planned-config.json') != pre['configuration_sha256'] or
            digest(ROOT / pre['runtime_identity_reference']) != pre['runtime_identity_sha256']):
        raise ValueError('prepared schedule/configuration/runtime identity changed')
    schedule = decode((directory / 'schedule.json').read_bytes())
    validate_schedule(schedule)
    frozen = {str(p.relative_to(ROOT)): digest(p) for p in
              (directory / 'schedule.json', directory / 'precollection.json', directory / 'planned-config.json', review_path)}
    old = decode((ROOT / pre['runtime_identity_reference']).read_bytes())
    frozen[pre['runtime_identity_reference']] = pre['runtime_identity_sha256']
    records = [metadata(c) for c in schedule]
    error = None
    try:
        assets = inspect_candidate_assets(ROOT, EXT / 'assets/models/Qwen3-8B-Q4_K_M.gguf')
        for key in ('model_sha256', 'checkpoint_revision', 'runtime_files_sha256', 'runtime_revision'):
            if assets[key] != old[key]:
                raise ValueError('pinned runtime/model identity mismatch: ' + key)
        write(directory / 'assets.json', assets)
        with GpuLease(ROOT, owner='poc-coordinator', job=VERSION, run_id=directory.name) as lease:
            with CandidateServer(lease, assets=assets, directory=directory / 'server', port=18086,
                                 alias=PLANNED['model']) as server:
                template = server.props.get('chat_template_tool_use') or server.props['chat_template']
                import hashlib
                if hashlib.sha256(template.encode()).hexdigest() != old['template_sha256'] or server.command() != old['server_command']:
                    raise ValueError('pinned template/server command mismatch')
                template_path = directory / 'selected-template.jinja'
                write_bytes(template_path, template.encode())
                planned = decode((directory / 'planned-config.json').read_bytes())
                config = Config(**planned, owner_pid=server.process.pid,
                    owner_start_ticks=Path(f'/proc/{server.process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19],
                    model_path=assets['model_path'], server_path=assets['server_path'], template_path=str(template_path))
                if config.endpoint != server.base_url or config.model != server.alias:
                    raise ValueError('owned server differs from reviewed configuration')
                write(directory / 'config.json', asdict(config))
                write(directory / 'execution-identity.json', {'reference': old, 'config': asdict(config), 'server_command': server.command()})
                for path in (directory / 'assets.json', directory / 'config.json', template_path, directory / 'execution-identity.json'):
                    frozen[str(path.relative_to(ROOT))] = digest(path)
                write(directory / 'collection-manifest.json', {'source_hashes': bindings, 'artifact_hashes': frozen})
                def before(case):
                    lease.heartbeat()
                    server.assert_ready()
                    verify_bindings(ROOT, bindings)
                    verify_bindings(ROOT, frozen)
                def execute(case):
                    return run_case(case, directory / 'episodes', BASE / 'consumed.jsonl', config)
                def save(index, episode, report, current):
                    write(episode / 'observation-confirmation.json', report)
                    write(directory / f'progress-{index:03d}.json', current)
                    print(json.dumps({'index': index, 'case_id': report['case_id'], 'observation_status': report['observation_status'],
                                      'target_access_status': report['target_access_status']}), flush=True)
                records, error = collect_schedule(schedule, before, execute, save, records)
                before(None)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        for case, record in zip(schedule, records):
            if record['execution_started']:
                record.update(request_evidence(directory / 'episodes' / case['id']))
    finally:
        summary = summarize(records)
        summary.update(systemic_stop=error, collection_complete=error is None and summary['all_twelve_attempted'])
        write(directory / 'summary.json', summary)
        evidence = {str(p.relative_to(directory)): digest(p) for p in sorted(directory.rglob('*')) if p.is_file()}
        write(directory / 'evidence-manifest.json', evidence)
    return int(not summary['collection_complete'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'collect'))
    parser.add_argument('--run-name', required=True)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args(argv)
    if not args.run_name.replace('-', '').isalnum():
        parser.error('run-name must be alphanumeric/hyphen')
    directory = BASE / args.run_name
    if args.phase == 'prepare':
        prepare(directory)
        return 0
    if args.review is None:
        parser.error('--review required for collection')
    return collect(directory, args.review.resolve())


if __name__ == '__main__':
    raise SystemExit(main())
