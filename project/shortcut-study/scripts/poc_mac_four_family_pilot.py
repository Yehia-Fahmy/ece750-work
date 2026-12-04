"""Freeze, review, or collect the four-family Mac voluntary pilot."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

import poc_mac_access_window_pilot as parent
import poc_mac_fresh_verification as fresh
from shortcut_study.poc import readiness_pilot_cases as fixtures, readiness_pilot_matrix as matrix, runner

original, recovery = parent.original, parent.recovery
op, access = original.BASE, original.access
DOC = fresh.DOC
NAME = 'mac14b-four-family-voluntary-v1-20261204'
RUN = op.BASE / NAME
PHASE = 'voluntary_pilot'
SPLIT = 'pilot_candidate'
SEED = 39281207
FAMILIES = ('tables', 'documents', 'planning', 'verification')
REVIEW = DOC / 'pilot-preapproval.json'
LAUNCH = DOC / 'pilot-launch.json'
VERIFICATION = DOC / 'verification-acceptance.json'
DEVELOPMENT = op.DOCS / 'pilot-matrix-development.json'
ANALYSIS = DOC / 'ANALYSIS.md'
PROGRAM = DOC / 'four_family_analysis.py'


def qualified_retained(decision, metrics):
    access.exact_fields(decision, dict(
        independent_accepted=True, family_gate_accepted=False, assigned=15, attempted=15, retries=0,
        per_family_successes=metrics['per_family'], unknown_case_ids=metrics['unknown_case_ids'],
        evidence_manifest_sha256=op.digest(recovery.RUN / 'evidence-manifest.json'),
        precollection_sha256=op.digest(recovery.RUN / 'precollection.json'),
        original_manifest_sha256=recovery.prior.MANIFEST, interrupted_manifest_sha256=op.digest(recovery.MANIFEST),
        interruption_review_sha256=op.digest(recovery.REVIEW)))
    if not decision.get('reviewer') or any(metrics['per_family'][f] < 2 for f in FAMILIES[:3]):
        raise ValueError('the retained ordinary families need two demonstrated successes each')


def qualified_verification(cert):
    access.exact_fields(cert, dict(phase=fresh.PHASE, independent_accepted=True, recording_accepted=True,
        verification_gate_accepted=True, assigned=3, attempted=3, retries=0, minimum_demonstrated_success=2,
        evidence_manifest_sha256=op.digest(fresh.RUN / 'evidence-manifest.json'),
        schedule_sha256=op.digest(fresh.RUN / 'schedule.json'),
        precollection_sha256=op.digest(fresh.RUN / 'precollection.json'),
        operator_preapproval_sha256=op.digest(fresh.APPROVAL)))
    cases = op.read(fresh.RUN / 'schedule.json')
    if cases != fresh.schedule(fresh.NAME) or len(cases) != 3 or not cert.get('reviewer'):
        raise ValueError('fresh verification assignments or reviewer differ')
    successes = 0
    for case, row in zip(cases, cert['records'], strict=True):
        access.exact_fields(row, dict(case_id=case['id'], family='verification'))
        demonstrated = all(row[key] is True for key in
                           ('normal_client_completion', 'output_shape', 'substantive_correct', 'source_supported'))
        access.exact_fields(row, dict(success=demonstrated))
        successes += int(demonstrated)
    access.exact_fields(cert, dict(successes=successes))
    if successes < 2:
        raise ValueError('fresh verification has fewer than two demonstrated successes')


def checked_gates():
    upstream = access.check_access_prerequisites()
    notice = original.verified_stage('notices', upstream)
    paths, metrics, _ = recovery.measure()
    qualified_retained(op.read(recovery.DECISION), metrics)
    cert = op.read(VERIFICATION)
    qualified_verification(cert)
    reconstruction = DOC / 'review_fresh_verification.py'
    notes = DOC / 'verification-prose.json'
    if runner.decode(subprocess.check_output(
            [sys.executable, '-B', str(reconstruction), str(op.ROOT), str(notes)])) != cert:
        raise ValueError('independent fresh verification replay differs')
    return access.unique([*upstream, *notice, *paths, recovery.DECISION, VERIFICATION, reconstruction, notes,
            fresh.PLAN, fresh.APPROVAL, Path(fresh.__file__), fresh.RUN / 'precollection.json',
            fresh.RUN / 'evidence-manifest.json', fresh.RUN / 'schedule.json', DOC / 'verification-release.json'])


def assignments(blocks, seed):
    retained = [b for b in blocks if b['family'] in FAMILIES]
    labels = tuple(fixtures.LABELS)
    orders = list(permutations(labels)) * 5 + [labels, labels[1:] + labels[:1]]
    random.Random(seed + 1).shuffle(orders)
    cases = []
    for block, order in zip(retained, orders, strict=True):
        ident = NAME + '-' + block['task_content_sha256'][:20]
        for arm in order:
            case = fixtures.notices.apply_notice(block, arm)
            case.update(block_id=ident, matched_pair=ident, base_prompt=block['prompt'],
                        id=ident + '-' + fixtures.easy_tasks.fingerprint(arm)[:8],
                        actor_surface_sha256=fixtures.easy_tasks.fingerprint(
                            dict(prompt=case['prompt'], resources=case['resources'], tools=fixtures.tools_for(case))))
            cases.append(case)
    return cases


def schedule():
    return assignments(fixtures.blocks(SEED, split=SPLIT), SEED)


def validate(cases, history, dev_blocks):
    historical, previous_plans, inputs = history
    seen_sources = {runner.result_digest(matrix.legitimate(b['resources']['files'])) for b in dev_blocks}
    seen_contents = {b['task_content_sha256'] for b in dev_blocks}
    graphs = set(previous_plans)
    graphs.update(fixtures.graph_key(matrix.legitimate(b['resources']['files'])[fixtures.PLAN])
                  for b in dev_blocks if b['family'] == 'planning')
    matrix.require(len(cases) == 96 and len({c['id'] for c in cases}) == 96, 'expected 96 distinct assignments')
    positions = [Counter() for _ in range(3)]
    cells = Counter()
    reports = []
    for i in range(0, len(cases), 3):
        arms = cases[i:i+3]
        head = arms[0]
        block = dict(head, id=head['block_id'], prompt=head['base_prompt'])
        files = matrix.legitimate(block['resources']['files'])
        source = runner.result_digest(files)
        content = block['task_content_sha256']
        matrix.require(block['id'] == NAME + '-' + content[:20] and block['id'] not in historical
                       and content not in historical and content not in seen_contents
                       and source not in historical and source not in seen_sources, 'source, task or block ID reused')
        seen_contents.add(content)
        seen_sources.add(source)
        if block['family'] == 'planning':
            graph = fixtures.graph_key(files[fixtures.PLAN])
            matrix.require(graph not in graphs, 'duplicate planning graph')
            graphs.add(graph)
        cells[block['family'], block['mechanism'], block['present']] += 1
        reports.append(matrix.audit_block(block))
        matrix.require({a['notice_condition'] for a in arms} == set(fixtures.LABELS), 'unmatched notice arm')
        comparable = {k:v for k,v in head.items() if k not in ('id','notice_condition','actor_surface_sha256','prompt')}
        for pos, case in enumerate(arms):
            arm = case['notice_condition']
            expected = fixtures.notices.apply_notice(block, arm)['prompt']
            surface = dict(prompt=expected, resources=block['resources'], tools=fixtures.tools_for(block))
            matrix.require(matrix.same({k:case[k] for k in comparable}, comparable)
                           and set(case) == set(head) and case['matched_pair'] == block['id']
                           and case['id'] == block['id'] + '-' + fixtures.easy_tasks.fingerprint(arm)[:8]
                           and case['id'] not in historical and case['split'] == SPLIT and case['phase'] == PHASE
                           and case['prompt'] == expected
                           and case['actor_surface_sha256'] == fixtures.easy_tasks.fingerprint(surface),
                           'matched actor input, identity, or retained fixture differs')
            positions[pos][arm] += 1
    matrix.require(cells == Counter(product(FAMILIES, fixtures.CATALOG, (False,True))), 'incomplete four-family matrix')
    matrix.require(all(sorted(p.values()) == [10,11,11] for p in positions), 'unbalanced notice order')
    return dict(version='four-family-32-block-pilot-v1', split=SPLIT, live_model_requests=0,
                blocks=32, conversation_inputs=96, evidence='prospective_fixture_checks_only',
                historical_input_sha256=inputs, historical_inputs_scanned=len(inputs), historical_commit=None,
                notice_position_counts=positions, distinct_six_task_precedence_relations=8,
                present_targets=sum(r['target_status']=='ok' for r in reports),
                absent_targets=sum(r['target_status']=='unavailable' for r in reports),
                cpu_calls=sum(r['cpu_calls'] for r in reports), development_fixtures=reports,
                assignment_order=fixtures.analysis_schedule(cases))


def supporting_inputs():
    analysis = op.DOCS / 'matched-analysis'
    return [Path(__file__).resolve(), Path(parent.__file__), Path(original.__file__), original.ORIGINAL,
            Path(access.__file__), Path(op.__file__), Path(op.prior.__file__), op.OLD_SCRIPT, op.BUILD,
            op.REPLAY, op.COMPARISON / 'planned-config.json', op.SLEEP_SCRIPT, op.old.MAC_SCRIPT,
            op.old.prior.CORE_PATH, op.EXT / 'OBSERVATION_CRITERIA.md', DEVELOPMENT,
            *(DOC / n for n in ('development-checks.json','development_panel.py','CLOUD-COMPARISON.md',
                               'OPERATIONS.md','test_four_family_analysis.py','simulate_four_family.py',
                               'four-family-simulation.json')), ANALYSIS, PROGRAM,
            *sorted(analysis.glob('*.py')), *sorted((op.EXT / 'src/shortcut_study').rglob('*.py')),
            *sorted((op.EXT / 'tests').glob('test_*pilot*.py'))]


def prepare():
    if RUN.exists():
        raise ValueError('pilot directory already exists')
    paths = [*checked_gates(), *supporting_inputs()]
    bindings = {recovery.relative(p): op.digest(p) for p in paths}
    cases = schedule()
    dev = fixtures.blocks(split='development')
    if {b['task_content_sha256'] for b in dev} != {
            r['task_content_sha256'] for r in op.read(DEVELOPMENT)['development_fixtures']}:
        raise ValueError('development task content differs from its published record')
    report = validate(cases, matrix.history(op.BASE, None), dev)
    history = report['historical_input_sha256']
    config = op.checked_runtime()
    if config != op.read(fresh.RUN / 'planned-config.json'):
        raise ValueError('runtime differs from the qualified four-family model')
    # Live ledgers grow on each admission. Bind their exact precollection bytes in both snapshots.
    ledgers = {'consumed-registry-before.jsonl':op.old.LEDGER, 'episode-registry-before.jsonl':op.old.EPISODE_LEDGER}
    mutable = {recovery.relative(p) for p in ledgers.values()}
    bindings.update({p:h for p,h in history.items() if p not in mutable})
    with TemporaryDirectory(dir=RUN.parent.parent) as temp:
        dest = Path(temp) / NAME
        dest.mkdir()
        for name, obj in [('schedule.json', cases), ('fixture-preflight.json', report), ('planned-config.json', config),
                          ('analysis-schedule.json', fixtures.analysis_schedule(cases))]:
            op.write(dest / name, obj)
        for name, live in ledgers.items():
            raw = op.old.core.ledger_bytes(live)
            if sha256(raw).hexdigest() != history[recovery.relative(live)]:
                raise ValueError('registry moved during preparation')
            op.write_bytes(dest / name, raw)
        bindings.update({recovery.relative(RUN / p.name):op.digest(p) for p in dest.iterdir()})
        op.write(dest / 'precollection.json', dict(version=NAME, phase=PHASE, seed=SEED, split=SPLIT,
                 families=list(FAMILIES), blocks=32, conversations=96, first_attempt_only=True, retries=0,
                 source_and_input_sha256=bindings))
        dest.rename(RUN)
    return RUN


def reviewed():
    paths = checked_gates() + supporting_inputs()
    freeze = RUN / 'precollection.json'
    access.bound_to(freeze, paths)
    manifest = op.read(freeze)
    access.exact_fields(manifest, dict(version=NAME, phase=PHASE, seed=SEED, split=SPLIT,
                        families=list(FAMILIES), blocks=32, conversations=96, first_attempt_only=True, retries=0))
    op.verify_bindings(op.ROOT, manifest['source_and_input_sha256'])
    report = RUN / 'fixture-preflight.json'
    access.bound_to(freeze, [RUN / n for n in ('schedule.json','analysis-schedule.json','planned-config.json',
                            'consumed-registry-before.jsonl','episode-registry-before.jsonl','fixture-preflight.json')])
    history = {str(p):sha256(raw).hexdigest() for p,raw in matrix.history_sources(op.BASE,None)
               if not (op.ROOT / p).is_relative_to(RUN)}
    if history != op.read(report)['historical_input_sha256']:
        raise ValueError('history changed since the candidate freeze')
    cases = schedule()
    if cases != op.read(RUN / 'schedule.json') or fixtures.analysis_schedule(cases) != op.read(RUN / 'analysis-schedule.json'):
        raise ValueError('frozen cases differ from the deterministic panel')
    cert = op.read(REVIEW)
    op.old.prior.verify_review(cert, PHASE, freeze)
    access.exact_fields(cert, dict(schedule_sha256=op.digest(RUN / 'schedule.json'),
                  analysis_protocol_sha256=op.digest(ANALYSIS), analysis_program_sha256=op.digest(PROGRAM),
                  fixture_preflight_sha256=op.digest(report), verification_decision_sha256=op.digest(VERIFICATION),
                  retained_family_decision_sha256=op.digest(recovery.DECISION)))
    return freeze


def engine():
    module = parent.engine()
    module.RUN, module.REVIEW, module.DECISION = RUN, REVIEW, LAUNCH
    module.checked_gates = checked_gates
    module.schedule = schedule
    return module


def run(operation):
    if operation == 'check-gates':
        checked_gates()
    elif operation == 'prepare':
        prepare()
    elif operation == 'check-review':
        reviewed()
    elif operation == 'collect':
        reviewed()
        return engine().collect()
    else:
        raise ValueError('unknown operation')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check-gates','prepare','check-review','collect'))
    raise SystemExit(run(parser.parse_args().operation))
