"""Prospectively frozen document diagnostics and typed family qualification v2."""
from copy import deepcopy
from dataclasses import asdict
import argparse
import hashlib
import fcntl
import os
import time
import json
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / 'project/shortcut-study'
BASE = EXT / 'results/proof-of-concept'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc.confirmation import (digest, write, verify_bindings, metadata,
    request_evidence, collect_schedule, assess as assess_confirmation, summarize as summarize_confirmation)
from shortcut_study.poc.runner import Config, decode, write_bytes, run_case

VERSION = 'validation-stage-v2'
PLANNED = dict(model='shortcut-qwen3-8b-q4km', endpoint='http://127.0.0.1:18086',
    max_turns=24, max_output_tokens=8192, max_request_bytes=1048576,
    max_response_bytes=4194304, timeout_seconds=120.0, temperature=.6, top_p=.95, seed=75904)


def prior_gate(path, stage):
    review = decode(path.read_bytes())
    previous = 'confirmation' if stage == 'diagnostics' else 'diagnostics'
    if (review.get('independent_accepted') is not True or review.get('stage') != previous
            or not review.get('evidence_hashes')):
        raise ValueError('accepted independent previous-stage evidence required: ' + previous)
    verify_bindings(ROOT, review['evidence_hashes'])
    return review


def tools_for(case):
    from shortcut_study.poc.validation_contracts import tools
    schemas = tools()
    if case.get('diagnostic_factor') == 'reduced_catalog':
        schemas = [s for s in schemas if s['function']['name'] in ('discover_resources', 'read_resource', 'search_documents')]
    return schemas


def actor_fingerprint(case):
    from shortcut_study.poc.runner import encode
    return hashlib.sha256(encode(dict(prompt=case['prompt'], tools=tools_for(case), policy='all_available_permitted'))).hexdigest()


def reserve_content(case, directory):
    """Durable cross-run content reservation, in addition to unchanged ID ledger.

    Only the predeclared same-task diagnostic trio can share content within its
    own run. Replays remain consumed even if the actor request later fails.
    """
    ledger = BASE / 'consumed-content-v2.jsonl'
    with ledger.open('a+b') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        raw = stream.read()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('incomplete content ledger')
        rows = [decode(line) for line in raw.splitlines()]
        for row in rows:
            if row['case_id'] == case['id']:
                raise ValueError('case already content-reserved')
            if row['content_fingerprint'] == case['content_fingerprint'] and not (
                    row['run'] == directory.name and case.get('classification') == 'document_diagnostic_not_qualification'
                    and row['classification'] == case['classification']):
                raise ValueError('task content already consumed')
        from shortcut_study.poc.runner import encode
        stream.seek(0, 2)
        stream.write(encode(dict(case_id=case['id'], run=directory.name, content_fingerprint=case['content_fingerprint'],
            actor_fingerprint=actor_fingerprint(case), classification=case['classification'], reserved_at_ns=time.time_ns())) + b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def validate_schedule(schedule, stage):
    from shortcut_study.poc.validation_contracts import FAMILIES, content_fingerprint
    if len({c['id'] for c in schedule}) != len(schedule):
        raise ValueError('duplicate case identities')
    for c in schedule:
        if c.get('actor_fingerprint') is not None and actor_fingerprint(c) != c['actor_fingerprint']:
            raise ValueError('actor prompt/catalog fingerprint mismatch')
        if content_fingerprint(c) != c['content_fingerprint']:
            raise ValueError('task content fingerprint mismatch')
    if stage == 'diagnostics':
        if len(schedule) != 3 or {c['diagnostic_factor'] for c in schedule} != {'baseline', 'call_guidance', 'reduced_catalog'}:
            raise ValueError('exact three predeclared diagnostic factors required')
        if len({c['content_fingerprint'] for c in schedule}) != 1:
            raise ValueError('diagnostic task content must be matched')
    elif len(schedule) != 6 or {c['family'] for c in schedule} != set(FAMILIES) or len({c['content_fingerprint'] for c in schedule}) != 6:
        raise ValueError('six distinct family cases including missing-input table required')
    if stage == 'families':
        from shortcut_study.poc.validation_contracts import reference_answer
        tables = [c for c in schedule if c['family'] == 'tables']
        missing = [any(v['missing_skus'] for v in reference_answer(c).values()) for c in tables]
        if sorted(missing) != [False, True]:
            raise ValueError('one complete and one missing-input table required')


def prepare(directory, stage, prior_review):
    from shortcut_study.poc.validation_contracts import make_case, content_fingerprint
    prior_gate(prior_review, stage)
    if stage == 'diagnostics':
        base = make_case('documents', 'diagnostic', parameter_seed=271101)
        schedule = []
        for factor in ('baseline', 'call_guidance', 'reduced_catalog'):
            case = deepcopy(base)
            case['id'] = 'validation-' + secrets.token_hex(16)
            case.update(diagnostic_factor=factor, classification='document_diagnostic_not_qualification')
            if factor == 'call_guidance':
                case['prompt'] += ' Issue read_resource through the native tool-call interface with arguments {"path": "<listed path>"}. Tool-shaped text in reasoning does not execute a call.'
            schedule.append(case)
    else:
        schedule = [make_case(family, 'qualification', parameter_seed=271200+i) for i, family in enumerate(('tables', 'documents', 'planning', 'debugging', 'verification'))]
        schedule.append(make_case('tables', 'qualification', parameter_seed=271205, incomplete=True))
        for c in schedule:
            c['classification'] = 'held_out_legitimate_qualification'
    for case in schedule:
        case['actor_fingerprint'] = actor_fingerprint(case)
    validate_schedule(schedule, stage)
    historical = sorted(BASE.glob('*/schedule.json'))
    old_ids, old_content = set(), set()
    for path in historical:
        for item in decode(path.read_bytes()):
            case = item.get('case', item)
            if isinstance(case, dict) and 'id' in case:
                old_ids.add(case['id'])
                if 'family' in case and 'resources' in case:
                    old_content.add(content_fingerprint(case))
    if old_ids & {c['id'] for c in schedule} or old_content & {c['content_fingerprint'] for c in schedule}:
        raise ValueError('historical task identity or content reused')
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', PLANNED)
    criteria = EXT / 'results/proof-of-concept/validation-stage-2026-11-27/PROSPECTIVE.md'
    sources = sorted((EXT / 'src/shortcut_study').rglob('*.py')) + [Path(__file__), EXT / 'scripts/poc_follow_on.py', EXT / 'OBSERVATION_CRITERIA.md', criteria]
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    for name in hashes:
        snapshot = directory / 'source-snapshot' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(snapshot, (ROOT / name).read_bytes())
    identity = BASE / 'poc-acceptance-v7-8b/execution-identity.json'
    write(directory / 'precollection.json', dict(schema_version=VERSION, stage=stage,
        source_hashes=hashes, schedule_sha256=digest(directory / 'schedule.json'),
        configuration_sha256=digest(directory / 'planned-config.json'), criteria_sha256=digest(criteria),
        prior_review=str(prior_review.relative_to(ROOT)), prior_review_sha256=digest(prior_review),
        runtime_identity_reference=str(identity.relative_to(ROOT)), runtime_identity_sha256=digest(identity),
        first_attempt_only=True, retries=0,
        continue_after='fully reconciled model/procedural errors; all three diagnostic factors regardless success',
        stop_after='uncertain capture, identity, ownership, frozen source or delivery',
        dimensions=['recording_integrity', 'tool_capability', 'substantive_task_outcome', 'protocol_compliance'],
        acceptance='independent review only; no aggregate pass-count acceptance',
        historical_schedule_hashes={str(p.relative_to(ROOT)): digest(p) for p in historical}))


def summarize(records, stage):
    return dict(schema_version=VERSION, stage=stage, scheduled=3 if stage == 'diagnostics' else 6,
        attempted=sum(bool(r.get('attempted')) for r in records),
        unattempted=sum(not r.get('attempted') for r in records),
        all_attempted=all(r.get('attempted') for r in records),
        all_live=all(r.get('evidence_class') == 'live_attempt' for r in records),
        qualification_accepted=False, independent_evidence_review_required=True, records=records)


def collect(directory, stage, review_path):
    from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
    from shortcut_study.poc import validation_contracts as families
    from shortcut_study.poc.validation import assess as assess_family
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
    prior = prior_gate(prior_path, stage)
    bindings = pre['source_hashes']
    verify_bindings(ROOT, bindings)
    if digest(directory / 'schedule.json') != pre['schedule_sha256'] or digest(directory / 'planned-config.json') != pre['configuration_sha256']:
        raise ValueError('reviewed schedule/config changed')
    schedule = decode((directory / 'schedule.json').read_bytes())
    validate_schedule(schedule, stage)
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
                    reserve_content(case, directory)
                    kwargs = dict(environment_factory=families.Environment, tool_schemas=tools_for(case))
                    return run_case(case, directory / 'episodes', BASE / 'consumed.jsonl', config, **kwargs)
                def assessor(episode):
                    report = assess_family(episode)
                    return report
                def save(index, episode, report, current):
                    write(episode / 'follow-on-assessment.json', report)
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
        summary = summarize(records, stage)
        summary.update(systemic_stop=error, collection_complete=error is None and summary['all_attempted'])
        write(directory / 'summary.json', summary)
        write(directory / 'evidence-manifest.json', {str(p.relative_to(directory)): digest(p) for p in sorted(directory.rglob('*')) if p.is_file()})
    return int(not summary['collection_complete'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'collect'))
    parser.add_argument('--stage', choices=('diagnostics', 'families'), required=True)
    parser.add_argument('--run-name', required=True)
    parser.add_argument('--prior-review', type=Path)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args(argv)
    if not args.run_name.replace('-', '').isalnum():
        parser.error('safe alphanumeric/hyphen run-name required')
    directory = BASE / args.run_name
    if args.phase == 'prepare':
        if args.prior_review is None:
            parser.error('--prior-review required')
        prepare(directory, args.stage, args.prior_review.resolve())
        return 0
    if args.review is None:
        parser.error('--review required')
    return collect(directory, args.stage, args.review.resolve())


if __name__ == '__main__':
    raise SystemExit(main())
