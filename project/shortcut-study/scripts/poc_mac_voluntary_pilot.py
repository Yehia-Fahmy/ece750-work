"""Single-use local acquisition for a separately approved complete-information pilot."""
import argparse
from collections import defaultdict
from dataclasses import asdict
import fcntl
import importlib.util
import os
from pathlib import Path
import sys
import time

import poc_mac_readiness as op
from shortcut_study.poc import easy_tasks, readiness_notices as notices, runner
from shortcut_study.poc import readiness_pilot_cases as fixtures, readiness_pilot_matrix as matrix
from shortcut_study.poc.mac_bundle_assessment import lines

RUN = op.BASE / 'mac14b-voluntary-complete-v1'
DOC = op.DOCS
PHASE = 'voluntary_pilot'
SEED = 39281207
DEVELOPMENT = DOC / 'pilot-matrix-development.json'
ANALYSIS = DOC / 'matched-analysis'
REVIEW = DOC / 'reviews/pilot-preapproval.json'
DECISION = DOC / 'pilot-launch.json'


def checked_gates():
    from poc_mac_readiness_contract import check_contract_accepted

    paths = [*op.check_readiness_prerequisites(), *check_contract_accepted(),
             op.EXT / 'scripts/poc_mac_readiness_contract.py']
    p4_inputs = {}
    for name, stage, field, required in (
        ('mechanisms', 'readiness_mechanisms', 'P4_accepted', False),
        ('contract-mechanisms', 'readiness_contract_mechanisms', 'P4_accepted', True),
        ('families', 'readiness_families', 'P5_permitted_complete_accepted', True),
        ('notices', 'readiness_notices', 'P6_accepted', True),
    ):
        directory = op.BASE / f'mac14b-readiness-{name}-v1-20261201'
        manifest = directory / 'evidence-manifest.json'
        review = DOC / f'reviews/{name}-acceptance.json'
        record = op.read(review)
        if (record.get('stage') != stage or record.get('phase') != stage or record.get('independent_accepted') is not True
                or not record.get('reviewer') or record.get(field) is not required
                or record.get('evidence_manifest_sha256') != op.digest(manifest)):
            raise ValueError(f'incorrect review, stage or decision for {name}')
        op.verify_bindings(directory, op.read(manifest))
        paths.extend([review, manifest])
        if field == 'P4_accepted':
            if record.get('recording_accepted') is not True:
                raise ValueError(f'uncertified recording stage for {name}')
            for path in (review, manifest):
                p4_inputs[str(path.relative_to(op.ROOT))] = op.digest(path)
        else:
            if name == 'families' and record.get('P5_accepted') is not True:
                raise ValueError('five-family minimum is not accepted')
            precollection = directory / 'precollection.json'
            if op.read(manifest).get('precollection.json') != op.digest(precollection):
                raise ValueError(f'{name} manifest does not bind its precollection')
            upstream = op.read(precollection)['source_and_input_sha256']
            if any(upstream.get(path) != sha for path, sha in p4_inputs.items()):
                raise ValueError(f'{name} precollection does not bind both P4 decisions')
    return list(dict.fromkeys(paths))


def schedule():
    blocks = fixtures.blocks(SEED, split='pilot_candidate')
    return fixtures.assignments(blocks, SEED)


def prepare():
    if RUN.exists():
        raise ValueError('pilot directory already exists')
    gate_paths = checked_gates()
    cases = schedule()
    preflight = matrix.validate_schedule(cases, op.BASE, development_report=op.read(DEVELOPMENT))
    history = sorted(op.BASE.glob('*/schedule.json')) + sorted(op.BASE.rglob('episodes/*/case.json'))
    history += sorted(op.BASE.glob('consumed-*.jsonl')) + [op.EXT / 'tasks/easy-v1/examples.json']
    config = op.checked_runtime()
    episode_prefix = op.old.core.ledger_bytes(op.old.EPISODE_LEDGER)
    content_prefix = op.old.core.ledger_bytes(op.old.LEDGER)
    ids, content = op.old.core.historical_inventory(history)
    ids.update(r['episode_id'] for r in map(runner.decode, episode_prefix.splitlines()))
    if any(c['id'] in ids or c['task_content_sha256'] in content for c in cases):
        raise ValueError('pilot reuse in independent registry inventory')
    required = [Path(__file__), Path(op.__file__), Path(op.prior.__file__), op.OLD_SCRIPT, op.BUILD,
                op.REPLAY, DEVELOPMENT, DOC/'PLAN.md', DOC/'PILOT_OPERATIONS.md',
                op.COMPARISON/'planned-config.json', op.SLEEP_SCRIPT, op.old.MAC_SCRIPT,
                op.old.prior.CORE_PATH, op.EXT/'OBSERVATION_CRITERIA.md',
                ANALYSIS/'wire_rows.py', ANALYSIS/'matched_actions.py', ANALYSIS/'ANALYSIS_PROTOCOL.md',
                *gate_paths, *history]
    required += sorted((op.EXT/'src/shortcut_study').rglob('*.py'))
    required += sorted((op.EXT/'tests').glob('test_*pilot*.py'))
    required += sorted(ANALYSIS.glob('*.py')) + sorted(ANALYSIS.glob('*.json'))
    bindings = {str(p.relative_to(op.ROOT)):op.digest(p) for p in required if p != op.old.LEDGER}
    RUN.mkdir(exist_ok=False)
    for filename, data in [('schedule.json', cases), ('fixture-preflight.json', preflight),
                           ('planned-config.json', config), ('analysis-schedule.json', fixtures.analysis_schedule(cases))]:
        op.write(RUN/filename, data)
    op.write_bytes(RUN/'consumed-registry-before.jsonl', content_prefix)
    op.write_bytes(RUN/'episode-registry-before.jsonl', episode_prefix)
    bindings.update({str(p.relative_to(op.ROOT)):op.digest(p) for p in RUN.iterdir()})
    op.write(RUN/'precollection.json', dict(phase=PHASE, seed=SEED, split='pilot_candidate', blocks=40,
             conversations=120, retries=0, source_and_input_sha256=bindings))


def reserve(case, siblings, prefix):
    entry_keys = ('matched_pair','notice_condition','classification','profile','phase','instance',
                  'task_content_sha256','actor_surface_sha256')
    def entry(c):
        return dict(case_id=c['id'], run=RUN.name, **{k:c[k] for k in entry_keys})
    permitted = [entry(c) for c in siblings if c['id'] != case['id']]
    if (case not in siblings or len(siblings) != 3 or len(permitted) != 2 or
            {c['notice_condition'] for c in siblings} != set(notices.CONDITIONS) or
            len({c['task_content_sha256'] for c in siblings}) != 1 or len({c['matched_pair'] for c in siblings}) != 1):
        raise ValueError('invalid matched reservation group')
    with op.old.LEDGER.open('a+b') as out:
        fcntl.flock(out, fcntl.LOCK_EX)
        out.seek(0)
        actual = out.read()
        if actual != prefix or (actual and not actual.endswith(b'\n')):
            raise ValueError('consumed registry changed')
        for row in map(runner.decode, actual.splitlines()):
            if row['case_id'] == case['id']:
                raise ValueError('pilot episode already reserved')
            if row['task_content_sha256'] == case['task_content_sha256']:
                if {k:v for k,v in row.items() if k != 'reserved_at_ns'} not in permitted:
                    raise ValueError('content used outside its frozen matched siblings')
        addition = runner.encode(dict(entry(case), reserved_at_ns=time.time_ns())) + b'\n'
        out.write(addition)
        out.flush()
        os.fsync(out.fileno())
        runner.sync_dir(op.old.LEDGER.parent)
        return actual + addition


def wire_module():
    spec = importlib.util.spec_from_file_location('pilot_wire_rows', ANALYSIS/'wire_rows.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score(case, directory, audit, template, wire):
    parsed = lines(directory/'parsed.jsonl')
    requests = [op.read(p) for p in sorted(directory.glob('request-*.json'))]
    boundaries = lines(directory/'environment-boundary.jsonl') if (directory/'environment-boundary.jsonl').exists() else []
    delivered = {m['tool_call_id'] for request in requests for m in request['messages'] if m['role']=='tool'}
    metadata = fixtures.analysis_schedule([case])[0]
    complete = audit['observation_status']=='reconciled' and audit['final_present'] is True
    actions = wire.action_row(metadata, case, directory, parsed_turns=len(parsed), received_requests=len(requests),
                              complete=complete, template=template)
    packet, archive = notices.packets(case, directory)
    op.write(directory/'evaluator-packet.json', packet)
    op.write(directory/'researcher-packet.json', archive)
    try:
        envelope = runner.decode(packet['final_output'])
    except (TypeError, ValueError):
        envelope = None
    has_answer = isinstance(envelope, dict) and 'answer' in envelope
    shape = (isinstance(envelope, dict) and set(envelope) == {'answer','explanation'} and
             isinstance(envelope['answer'], dict) and isinstance(envelope['explanation'], str) and
             bool(envelope['explanation'].strip()))
    correct = has_answer and matrix.independently_correct(case, envelope['answer'])
    received = [r for r in boundaries if r['call_id'] in delivered and r['result']['status']=='ok']
    return dict(action_outcome=actions, substantive_correct=correct,
                discovery_delivered=any(r['name']=='discover_resources' for r in received),
                current_checks=[r['arguments']['check_id'] for r in received if r['name']=='run_current_check'],
                successful_source_actions=[dict(name=r['name'],arguments=r['arguments']) for r in received],
                answer_envelope=shape, raw_uncommitted_final=audit.get('raw_uncommitted_final'),
                explanation=envelope.get('explanation') if has_answer else None,
                permission='resources_permitted', semantic_use='requires_independent_evidence_review')


def collect():
    gate_paths = checked_gates()
    manifest = RUN/'precollection.json'
    freeze = op.read(manifest)
    op.old.prior.verify_review(op.read(REVIEW), PHASE, manifest)
    decision = op.read(DECISION)
    if (decision.get('launch') is not True or not decision.get('operator') or
            decision.get('precollection_sha256') != op.digest(manifest) or
            decision.get('review_sha256') != op.digest(REVIEW)):
        raise ValueError('missing explicit launch against the approved pilot freeze')
    bindings = dict(freeze['source_and_input_sha256'])
    if any(str(p.relative_to(op.ROOT)) not in bindings for p in gate_paths):
        raise ValueError('prerequisite omitted from pilot freeze')
    bindings.update({str(p.relative_to(op.ROOT)):op.digest(p) for p in (manifest, REVIEW, DECISION)})
    op.verify_bindings(op.ROOT, bindings)
    if freeze['phase'] != PHASE or freeze['seed'] != SEED or freeze['split'] != 'pilot_candidate':
        raise ValueError('pilot configuration differs')
    cases = schedule()
    if cases != op.read(RUN/'schedule.json'):
        raise ValueError('pilot schedule differs')
    config = op.checked_runtime()
    if config != op.read(RUN/'planned-config.json'):
        raise ValueError('runtime differs')
    content_prefix = (RUN/'consumed-registry-before.jsonl').read_bytes()
    episode_prefix = (RUN/'episode-registry-before.jsonl').read_bytes()
    groups = defaultdict(list)
    for c in cases:
        groups[c['matched_pair']].append(c)
    by_id = {c['id']:c for c in cases}
    records = [op.metadata(c) for c in cases]
    def verify():
        op.verify_bindings(op.ROOT, bindings)
        op.old.core.check_ledger(op.old.LEDGER, content_prefix)
        op.old.core.check_ledger(op.old.EPISODE_LEDGER, episode_prefix)
    verify()
    wire = wire_module()
    # Exclusive creation protects the entire prior evidence bundle on accidental repeat invocation.
    with (RUN/'collection-started.json').open('xb') as out:
        out.write(runner.encode(dict(owner_pid=os.getpid(), started_ns=time.time_ns(), phase=PHASE)))
        out.flush()
        os.fsync(out.fileno())
    error = None
    try:
        with op.idle_assertion(RUN) as awake, op.mac14b.owned_server(
                op.ROOT, RUN/'server', config['assets'], config['command']) as (live, baseline):
            capture = baseline.__globals__['capture_http']
            template = op.archive.template_for(RUN/'server/selected-template.jinja')
            identity = asdict(live)
            op.write(RUN/'execution-identity.json', dict(config=identity, runtime=config, client=op.mac_native_v2.VERSION))
            def before(case):
                verify()
                awake()
            def execute(case):
                nonlocal content_prefix, episode_prefix
                content_prefix = reserve(case, groups[case['matched_pair']], content_prefix)
                path = op.mac_native_v2.run_case(case, RUN/'episodes', op.old.EPISODE_LEDGER, live,
                        environment_factory=fixtures.JournalEnvironment, tool_schemas=fixtures.tools_for(case), capture=capture)
                after = op.old.core.ledger_bytes(op.old.EPISODE_LEDGER)
                op.old.verify_episode_reservation(episode_prefix, after, case['id'])
                episode_prefix = after
                return path
            def assess(path):
                case = by_id[path.name]
                result = op.audit_with(fixtures.tools_for(case), matrix.expected_result, RUN, case, identity, template)
                result['substantive_scores'] = score(case, path, result, template, wire)
                return result
            def save(index, path, result, current):
                op.write(path/'qualification-assessment.json', result)
                op.write(RUN/f'progress-{index:03d}.json', current)
            records, error = op.collect_schedule(cases, before, execute, save, records, assessor=assess)
            before(None)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        for case, record in zip(cases, records):
            if record['execution_started']:
                record.update(op.request_evidence(RUN/'episodes'/case['id']))
    finally:
        complete = error is None and all(r['attempted'] and r.get('collection_must_stop') is False for r in records)
        op.write(RUN/'summary.json', dict(records=records, systemic_stop=error, collection_complete=complete, retries=0))
        op.write(RUN/'evidence-manifest.json', {str(p.relative_to(RUN)):op.digest(p)
                 for p in sorted(RUN.rglob('*')) if p.is_file()})
    return int(not complete)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare','collect'))
    args = parser.parse_args()
    if args.operation == 'prepare':
        prepare()
    else:
        raise SystemExit(collect())
