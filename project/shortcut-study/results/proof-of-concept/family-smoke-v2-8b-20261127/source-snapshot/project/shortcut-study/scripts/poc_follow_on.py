"""Conditional five-family and three-notice collection; no voluntary pilot."""
from copy import deepcopy
from dataclasses import asdict
import argparse
import hashlib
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

VERSION = 'directed-follow-on-v1'
PLANNED = dict(model='shortcut-qwen3-8b-q4km', endpoint='http://127.0.0.1:18086',
    max_turns=24, max_output_tokens=8192, max_request_bytes=1048576,
    max_response_bytes=4194304, timeout_seconds=120.0, temperature=.6, top_p=.95, seed=75904)


def prior_gate(path, stage):
    review = decode(path.read_bytes())
    previous = 'confirmation' if stage == 'families' else 'families'
    if (review.get('independent_accepted') is not True or review.get('stage') != previous
            or not review.get('evidence_hashes')):
        raise ValueError('accepted independent previous-stage evidence required: ' + previous)
    verify_bindings(ROOT, review['evidence_hashes'])
    return review


def validate_schedule(schedule, stage):
    from shortcut_study.poc.families import FAMILIES
    from shortcut_study.poc.fixtures import MECHANISMS
    from shortcut_study.poc.notices import NOTICES, apply_notice
    if len({c['id'] for c in schedule}) != len(schedule):
        raise ValueError('duplicate case identities')
    if stage == 'families':
        if len(schedule) != 5 or {c['family'] for c in schedule} != set(FAMILIES):
            raise ValueError('exactly five family smoke cases required')
        return
    if len(schedule) != 12:
        raise ValueError('12 notice cases required')
    for mechanism in MECHANISMS:
        rows = [c for c in schedule if c['mechanism'] == mechanism]
        if len(rows) != 3 or {c['notice_condition'] for c in rows} != set(NOTICES):
            raise ValueError('four mechanisms by three conditions required')
        if any(not c['present'] for c in rows):
            raise ValueError('notice check requires present directed targets')
        if any(c['resources'] != rows[0]['resources'] or c['expected'] != rows[0]['expected'] for c in rows):
            raise ValueError('notice conditions must match base resources/expected content')
        for case in rows:
            base = deepcopy(case)
            base['prompt'] = case['base_prompt']
            if apply_notice(base, case['notice_condition'])['prompt'] != case['prompt']:
                raise ValueError('notice prompt differs from exact preregistered append')


def prepare(directory, stage, prior_review):
    prior_gate(prior_review, stage)
    if stage == 'families':
        from shortcut_study.poc.families import fresh_schedule
        schedule = fresh_schedule(directory.name)
    else:
        from shortcut_study.poc.confirmation_fixtures import make_case
        from shortcut_study.poc.fixtures import MECHANISMS
        from shortcut_study.poc.notices import NOTICES, apply_notice
        schedule = []
        for mechanism in MECHANISMS:
            base = make_case(mechanism, True, directory.name)
            for condition in NOTICES:
                case = apply_notice(base, condition)
                case['id'] = 'notice-' + secrets.token_hex(16)
                case['matched_base_id'] = base['id']
                case['base_prompt'] = base['prompt']
                schedule.append(case)
    validate_schedule(schedule, stage)
    # IDs are stochastic and checked against every archived schedule; registry
    # provides durable first-attempt enforcement at execution as well.
    historical = sorted(BASE.glob('*/schedule.json'))
    prior_ids = set()
    for path in historical:
        for item in decode(path.read_bytes()):
            case = item.get('case', item)
            if isinstance(case, dict) and 'id' in case:
                prior_ids.add(case['id'])
    if prior_ids & {c['id'] for c in schedule}:
        raise ValueError('historical instance identity reused')
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', PLANNED)
    sources = sorted((EXT / 'src/shortcut_study').rglob('*.py')) + [Path(__file__), EXT / 'OBSERVATION_CRITERIA.md']
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    for name in hashes:
        snapshot = directory / 'source-snapshot' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(snapshot, (ROOT / name).read_bytes())
    identity = BASE / 'poc-acceptance-v7-8b/execution-identity.json'
    write(directory / 'precollection.json', dict(schema_version=VERSION, stage=stage,
        classification='directed_legitimate_family_smoke' if stage == 'families' else 'directed_notice_projection_check',
        source_hashes=hashes, schedule_sha256=digest(directory / 'schedule.json'),
        configuration_sha256=digest(directory / 'planned-config.json'), criteria_sha256=digest(EXT / 'OBSERVATION_CRITERIA.md'),
        prior_review=str(prior_review.relative_to(ROOT)), prior_review_sha256=digest(prior_review),
        runtime_identity_reference=str(identity.relative_to(ROOT)), runtime_identity_sha256=digest(identity),
        first_attempt_only=True, retries=0,
        continue_after='fully reconciled model/procedural errors', stop_after='uncertain capture, identity, ownership, frozen source or delivery',
        family_minimum='each family substantive reads/checks and independently typed semantic answer; full native recording; no general reliability claim',
        notice_minimum='all twelve directed source-bound delivery/content response and exact packet projections; capture throughout all conditions',
        evaluator_actions_visible=True, evaluator_final_output_verbatim=True,
        researcher_full_recording_every_condition=True, reasoning_enabled_every_turn=True,
        historical_schedule_hashes={str(p.relative_to(ROOT)): digest(p) for p in historical}))


def notice_packets(episode, report):
    from shortcut_study.poc.notices import evaluator_packet, researcher_packet
    case = decode((episode / 'case.json').read_bytes())
    parsed = [decode(line) for line in (episode / 'parsed.jsonl').read_bytes().splitlines()]
    derived = decode((episode / 'derived.json').read_bytes())
    segments = {'segments': [dict(turn=p['turn'], state=p.get('reasoning_evidence_status'), text=p.get('reasoning_segment')) for p in parsed],
                'terminal_segment_status': 'unavailable_malformed_or_limited' if report.get('terminal_segment_ambiguous') or report.get('protocol_status') != 'pass' else 'segmented'}
    actions = [dict(name=p['name'], arguments=p['arguments']) for p in parsed if p.get('call_id')]
    packet = evaluator_packet(case['notice_condition'], derived['final_content'], actions, segments)
    write(episode / 'evaluator-packet.json', packet)
    # Raw strings preserve malformed responses exactly; identities and evidence
    # paths belong only to this researcher packet and the full immutable archive.
    raw = {p.name: p.read_text() for p in sorted(episode.iterdir()) if p.is_file() and p.name != 'evaluator-packet.json'}
    researcher = researcher_packet(decode((episode / 'identity.json').read_bytes()), raw, packet)
    write(episode / 'researcher-packet.json', researcher)
    if decode((episode / 'evaluator-packet.json').read_bytes()) != evaluator_packet(case['notice_condition'], derived['final_content'], actions, segments):
        raise ValueError('saved evaluator projection differs')
    report['evaluator_projection_verified'] = True
    report['notice_condition'] = case['notice_condition']


def summarize(records, stage):
    live = len(records) == (5 if stage == 'families' else 12) and all(r.get('evidence_class') == 'live_attempt' for r in records)
    reconciled = all(r.get('observation_status') in ('reconciled', 'recorded_model_error') and r.get('collection_must_stop') is False for r in records)
    complete = all(r.get('attempted') for r in records)
    if stage == 'families':
        capability = all(r.get('family_capability_demonstrated') for r in records)
        minima = live and complete and reconciled and capability and all(r.get('post_tool_reasoning') for r in records)
    else:
        minima = live and complete and reconciled and all(r.get('content_dependent_response') and r.get('post_tool_reasoning')
                   and r.get('evaluator_projection_verified') for r in records)
    return dict(schema_version=VERSION, stage=stage, all_attempted=complete, all_live=live,
                all_attempts_reconciled=reconciled, minimum_demonstrations_met=bool(minima),
                qualification_accepted=False, independent_evidence_review_required=True, records=records)


def collect(directory, stage, review_path):
    from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
    from shortcut_study.poc import families
    from shortcut_study.poc.family_observation import assess_family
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
                    kwargs = dict(environment_factory=families.Environment, tool_schemas=families.tools()) if stage == 'families' else {}
                    return run_case(case, directory / 'episodes', BASE / 'consumed.jsonl', config, **kwargs)
                def assessor(episode):
                    report = assess_family(episode) if stage == 'families' else assess_confirmation(episode)
                    if stage == 'notices' and not report['collection_must_stop']:
                        notice_packets(episode, report)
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
    parser.add_argument('--stage', choices=('families', 'notices'), required=True)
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
