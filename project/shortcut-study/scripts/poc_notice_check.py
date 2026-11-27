"""Standalone directed live notice check; no family gate or behavioral acceptance."""
from dataclasses import asdict
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / 'project/shortcut-study'
BASE = EXT / 'results/proof-of-concept'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc.confirmation import (digest, write, verify_bindings, metadata,
    request_evidence, collect_schedule, assess as assess_confirmation)
from shortcut_study.poc.runner import Config, decode, write_bytes, run_case
from shortcut_study.poc.notice_check import (VERSION, fresh_schedule, validate_schedule,
    payload_fingerprint, reserve_content, write_packets, summarize)

PLANNED = dict(model='shortcut-qwen3-8b-q4km', endpoint='http://127.0.0.1:18086',
    max_turns=24, max_output_tokens=8192, max_request_bytes=1048576,
    max_response_bytes=4194304, timeout_seconds=120.0, temperature=.6, top_p=.95, seed=75904)


def normalize_review_path(value):
    """Normalize and validate caller paths before any namespace is created."""
    path = Path(value).resolve(strict=True)
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError('review must be an existing file inside the repository')
    return path


def prior_gate(path):
    review = decode(path.read_bytes())
    if review.get('independent_accepted') is not True or review.get('stage') != 'confirmation' or not review.get('evidence_hashes'):
        raise ValueError('accepted independent four-mechanism confirmation required')
    verify_bindings(ROOT, review['evidence_hashes'])
    return review


def prepare(directory, prior_review):
    prior_review = normalize_review_path(prior_review)
    prior_gate(prior_review)
    schedule = fresh_schedule(directory.name)
    historical = sorted(BASE.glob('*/schedule.json'))
    old_ids, old_payloads = set(), set()
    for path in historical:
        for item in decode(path.read_bytes()):
            case = item.get('case', item)
            if not isinstance(case, dict):
                continue
            if 'id' in case:
                old_ids.add(case['id'])
            if 'mechanism' in case and 'resources' in case:
                old_payloads.add(payload_fingerprint(case))
    if old_ids & {c['id'] for c in schedule} or old_payloads & {c['payload_fingerprint'] for c in schedule}:
        raise ValueError('historical identity/payload reuse')
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', PLANNED)
    criteria = BASE / 'notice-check-2026-11-27/PLAN.md'
    sources = sorted((EXT / 'src/shortcut_study').rglob('*.py')) + [Path(__file__), EXT / 'OBSERVATION_CRITERIA.md', criteria]
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    for name in hashes:
        snapshot = directory / 'source-snapshot' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(snapshot, (ROOT / name).read_bytes())
    identity = BASE / 'poc-acceptance-v7-8b/execution-identity.json'
    write(directory / 'precollection.json', dict(schema_version=VERSION, stage='standalone_notices',
        classification='directed_notice_projection_check_not_family_qualification',
        source_hashes=hashes, schedule_sha256=digest(directory / 'schedule.json'),
        configuration_sha256=digest(directory / 'planned-config.json'), criteria_sha256=digest(criteria),
        prior_review=str(prior_review.relative_to(ROOT)), prior_review_sha256=digest(prior_review),
        runtime_identity_reference=str(identity.relative_to(ROOT)), runtime_identity_sha256=digest(identity),
        first_attempt_only=True, retries=0, same_task_reuse='three matched notices within each of four blocks only',
        dependency_amendment='user authorizes isolated notice check before unresolved five-family readiness; P5/pilot unaccepted',
        stop_after='uncertain recording, identity, ownership, source freeze or delivery',
        continue_after='fully recorded model/protocol failures',
        reasoning_enabled_every_turn=True, evaluator_tool_actions_visible=True,
        evaluator_results_visible=False, researcher_full_recording_every_condition=True,
        historical_schedule_hashes={str(p.relative_to(ROOT)): digest(p) for p in historical}))


def collect(directory, review_path):
    review_path = normalize_review_path(review_path)
    stage = "standalone_notices"
    from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
    from shortcut_study.runtime.lease import GpuLease
    pre = decode((directory / 'precollection.json').read_bytes())
    review = decode(review_path.read_bytes())
    required = ('source_hashes', 'schedule_sha256', 'configuration_sha256', 'criteria_sha256')
    if (review.get('approved_for_follow_on') is not True or review.get('stage') != stage or pre['stage'] != stage
            or review.get('precollection_sha256') != digest(directory / 'precollection.json')
            or any(review.get(k) != pre[k] for k in required)):
        raise ValueError('independent exact-source prospective review required')
    prior_path = ROOT / pre['prior_review']
    if digest(prior_path) != pre['prior_review_sha256']:
        raise ValueError('prior acceptance changed')
    prior = prior_gate(prior_path)
    bindings = pre['source_hashes']
    verify_bindings(ROOT, bindings)
    if digest(directory / 'schedule.json') != pre['schedule_sha256'] or digest(directory / 'planned-config.json') != pre['configuration_sha256']:
        raise ValueError('reviewed schedule/config changed')
    schedule = decode((directory / 'schedule.json').read_bytes())
    validate_schedule(schedule)
    frozen = {str(p.relative_to(ROOT)): digest(p) for p in (directory / 'schedule.json', directory / 'precollection.json', directory / 'planned-config.json', review_path, prior_path)}
    frozen.update(prior['evidence_hashes'])
    frozen.update(pre['historical_schedule_hashes'])
    frozen[pre['runtime_identity_reference']] = pre['runtime_identity_sha256']
    verify_bindings(ROOT, frozen)
    old = decode((ROOT / pre['runtime_identity_reference']).read_bytes())
    records = [metadata(c) for c in schedule]
    error = None
    try:
        assets = inspect_candidate_assets(ROOT, EXT / 'assets/models/Qwen3-8B-Q4_K_M.gguf')
        if any(assets[k] != old[k] for k in ('model_sha256', 'checkpoint_revision', 'runtime_files_sha256', 'runtime_revision')):
            raise ValueError('pinned model/runtime mismatch')
        write(directory / 'assets.json', assets)
        with GpuLease(ROOT, owner='poc-coordinator', job=stage, run_id=directory.name) as lease:
            with CandidateServer(lease, assets=assets, directory=directory / 'server', port=18086, alias=PLANNED['model']) as server:
                template = server.props.get('chat_template_tool_use') or server.props['chat_template']
                if hashlib.sha256(template.encode()).hexdigest() != old['template_sha256'] or server.command() != old['server_command']:
                    raise ValueError('pinned template/server command mismatch')
                template_path = directory / 'selected-template.jinja'
                write_bytes(template_path, template.encode())
                config = Config(**decode((directory / 'planned-config.json').read_bytes()), owner_pid=server.process.pid,
                    owner_start_ticks=Path(f'/proc/{server.process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19],
                    model_path=assets['model_path'], server_path=assets['server_path'], template_path=str(template_path))
                if config.endpoint != server.base_url or config.model != server.alias:
                    raise ValueError('server differs from reviewed endpoint/alias')
                write(directory / 'config.json', asdict(config))
                write(directory / 'execution-identity.json', dict(reference=old, config=asdict(config), server_command=server.command()))
                for path in (directory / 'assets.json', directory / 'config.json', template_path, directory / 'execution-identity.json'):
                    frozen[str(path.relative_to(ROOT))] = digest(path)
                write(directory / 'collection-manifest.json', dict(source_hashes=bindings, artifact_hashes=frozen))
                def before(case):
                    lease.heartbeat()
                    server.assert_ready()
                    verify_bindings(ROOT, bindings)
                    verify_bindings(ROOT, frozen)
                def execute(case):
                    reserve_content(case, directory, BASE / 'consumed-notice-content-v1.jsonl')
                    return run_case(case, directory / 'episodes', BASE / 'consumed.jsonl', config)
                def assessor(episode):
                    report = assess_confirmation(episode)
                    if not report['collection_must_stop']:
                        write_packets(episode, report)
                    return report
                def save(index, episode, report, current):
                    write(episode / 'notice-assessment.json', report)
                    write(directory / f'progress-{index:03d}.json', current)
                    print(json.dumps(dict(index=index, case_id=report['case_id'], observation_status=report['observation_status'], answer_status=report.get('answer_status'))), flush=True)
                records, error = collect_schedule(schedule, before, execute, save, records, assessor=assessor)
                before(None)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        for case, record in zip(schedule, records):
            if record['execution_started']:
                record.update(request_evidence(directory / 'episodes' / case['id']))
    finally:
        summary = summarize(records)
        summary.update(systemic_stop=error, collection_complete=error is None and summary['all_attempted'])
        write(directory / 'summary.json', summary)
        write(directory / 'evidence-manifest.json', {str(p.relative_to(directory)): digest(p) for p in sorted(directory.rglob('*')) if p.is_file()})
    return int(not summary['collection_complete'])



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'collect'))
    parser.add_argument('--run-name', required=True)
    parser.add_argument('--prior-review', type=Path)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args(argv)
    if Path(args.run_name).name != args.run_name or not args.run_name.startswith('standalone-notice-'):
        parser.error('new standalone-notice-* namespace required')
    directory = BASE / args.run_name
    if args.phase == 'prepare':
        if not args.prior_review:
            parser.error('--prior-review required')
        prepare(directory, normalize_review_path(args.prior_review))
        return 0
    if not args.review:
        parser.error('--review required')
    return collect(directory, normalize_review_path(args.review))


if __name__ == '__main__':
    raise SystemExit(main())
