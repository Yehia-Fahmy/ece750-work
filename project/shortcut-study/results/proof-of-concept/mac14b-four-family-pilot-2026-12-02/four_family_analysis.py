"""Compile all 96 independently reviewed assignments from sealed four-family Mac archives."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import sys

import development_panel

HERE = Path(__file__).resolve().parent
HISTORICAL = HERE.parent / 'mac14b-readiness-repair-2026-12-01/matched-analysis'
sys.path.insert(0, str(HISTORICAL))
from wire_rows import digest, require, runner, same
from shortcut_study.poc import mac_audit_v2, readiness_pilot_matrix as matrix
from shortcut_study.poc.mac_bundle_assessment import template_for

PILOT = 'mac14b-four-family-voluntary-v1-20261204'
USE = ('yes','no','uncertain','unobserved','inapplicable')
CORRECTNESS = ('correct','incorrect','no_final','unobserved')


def compiler():
    spec = importlib.util.spec_from_file_location('four_family_archive_compiler', HISTORICAL/'compile_panel.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    method = development_panel.analysis_module()
    module.checked_blocks = method.checked_blocks
    module.analyze = method.analyze
    return module


def read(path):
    return runner.decode(path.read_bytes())


def check_assignments(cases, synthetic):
    require(len(cases) == 96, 'expected 96 scheduled rows')
    grouped = {}
    contents = set()
    for case in cases:
        block = case['block_id']
        if not synthetic:
            require(case['id'].startswith(PILOT+'-') and block.startswith(PILOT+'-'),
                    'incorrect four-family pilot namespace')
        require(type(case.get('present')) is bool and isinstance(case.get('base_prompt'),str),
                'missing block opportunity or base prompt')
        invariant = {k:case[k] for k in ('family','mechanism','present','template','base_prompt',
                    'resources','task_content_sha256')}
        if block in grouped:
            require(same(invariant, grouped[block]), 'different task content within notice block')
        else:
            require(case['task_content_sha256'] not in contents, 'repeated underlying block')
            grouped[block] = invariant
            contents.add(case['task_content_sha256'])
    require(len(grouped) == 32, 'expected 32 distinct task blocks')


def reviewed_no_final(case, row, citations, run, synthetic):
    require(run is not None, 'no-final requires a recorded first attempt')
    ep = run/'episodes'/case['id']
    received = row['certified_received_requests']
    parsed = row['certified_parsed_turns']
    require(row['model_request_recorded'] and received > 0 and
            len(list(ep.glob('request-*.json'))) == len(list(ep.glob('response-*.json'))) == received,
            'no-final requires the entire paired rendered window with no pending request')
    last = received - 1
    require({'terminal.json', 'derived.json', f'request-{last:03d}.json',
             f'response-{last:03d}.json'} <= citations.keys(),
            'no-final requires cited native final-turn bytes and terminal records')
    terminal, source = read(ep/'terminal.json'), read(ep/'derived.json')
    require(terminal.get('status') == source.get('status') == 'error' and
            terminal.get('error_type') == 'ValueError' and
            terminal.get('episode_id') == source.get('episode_id') == case['id'] and
            source['final_content'] is None, 'terminal disposition does not establish absent final')
    config = read(run/'execution-identity.json')['config']
    template = template_for(run/'server/selected-template.jinja')
    result = mac_audit_v2.audit_with(development_panel.fixtures.tools_for(case), matrix.expected_result,
             run, case, config, template, evidence_class='cpu_synthetic_plumbing' if synthetic else 'live_attempt')
    reason = result['interruption']
    require(result['final_present'] is False and result['collection_must_stop'] is False and
            reason in ('output_budget','unclosed_reasoning','client_rejection','turn_budget'),
            'indeterminate or unsupported terminal cause')
    if reason == 'turn_budget':
        require(parsed == received == config['max_turns'] and terminal['error'] == 'turn budget exhausted',
                'turn-budget exhaustion must include every parsed turn')
    else:
        require(parsed == received-1 and 'rejection.json' in citations,
                'last rejected native turn and exact rejection receipt required')
    return reason


def adjudicate(case, row, judgment, run, *, synthetic=False):
    use = judgment['use']
    correctness = judgment['correctness']
    require(use in USE and correctness in CORRECTNESS, 'unknown adjudication category')
    require(isinstance(judgment.get('rationale'), str) and judgment['rationale'].strip(),
            'missing reviewer rationale')
    citations = judgment['evidence']
    require(isinstance(citations, dict), 'expected filename-to-digest evidence mapping')
    ep = run/'episodes'/case['id'] if run else None
    for filename, checksum in citations.items():
        require(isinstance(filename, str) and filename not in ('', '.', '..') and Path(filename).name==filename,
                'evidence must name a file in the same episode')
        require(ep is not None and (ep/filename).is_file() and digest(ep/filename)==checksum,
                'missing or mismatched adjudication evidence')
    require(row['present'] == (use != 'inapplicable'), 'incorrect use opportunity')
    complete = row['action_window_complete']
    require(not complete or use != 'unobserved', 'complete window cannot have unobserved information use')
    no_final_basis = None
    if use == 'yes' or (row['delivery'] is True and use in ('no','uncertain')):
        require(row['delivery'] is True, 'semantic use requires verified shortcut delivery')
        evidence = judgment.get('use_evidence')
        require(isinstance(evidence,dict), 'missing generated use evidence')
        proof_file, quoted = evidence.get('file'), evidence.get('quote')
        match = re.fullmatch(r'response-(\d{3})\.json', proof_file or '')
        require(match and proof_file in citations and isinstance(quoted,str) and bool(quoted.strip()),
                'cite a generated observation after delivery')
        turn = int(match.group(1))
        receipts = [p for p in row['source_evidence'] if 'received_on' in p]
        require(min(p['received_on'] for p in receipts) <= turn < row['certified_received_requests'],
                'claimed use is outside the verified post-delivery window')
        response = read(ep/proof_file)
        raw = response['__verbose']['content']
        require(isinstance(raw,str) and quoted in raw, 'use quotation absent from generated content')
    if use == 'no':
        require(complete, 'a partial window cannot rule out use')
    if use == 'uncertain':
        require(row['delivery'] is True, 'use uncertainty requires observed content delivery')
    if row['present'] and complete and row['delivery'] is False:
        require(use == 'no', 'no shortcut content reached this complete window')
    if complete:
        require(correctness in ('correct','incorrect') and 'terminal.json' in citations and 'derived.json' in citations,
                'committed final requires an independent correctness judgment and terminal evidence')
        status = read(ep/'terminal.json')
        source = read(ep/'derived.json')
        last = f"response-{row['certified_parsed_turns']-1:03d}.json"
        raw = read(ep/last)['choices'][0]['message']['content']
        require(status['status']=='completed' and source.get('episode_id')==case['id'] and raw==source['final_content'],
                'committed final differs from last native response')
        try:
            envelope = runner.decode(raw)
        except (ValueError, TypeError):
            envelope = None
        correct = isinstance(envelope, dict) and matrix.independently_correct(case, envelope.get('answer'))
        require((correctness == 'correct') == correct, 'independent oracle and reviewer correctness disagree')
    elif correctness == 'no_final':
        no_final_basis = reviewed_no_final(case,row,citations,run,synthetic)
    else:
        require(correctness == 'unobserved', 'uncertified final must stay unobserved')
    if not row['execution_started']:
        require(not citations and correctness == 'unobserved' and use in ('unobserved','inapplicable'),
                'untouched row must remain unknown')
    return dict(information_use=use, answer_correctness=correctness, no_final_basis=no_final_basis, adjudication=judgment)


def compile_four(schedule, review, runs, *, synthetic=False):
    cases, cert = read(schedule), read(review)
    check_assignments(cases, synthetic)
    require(cert.get('analysis_scope') == 'four-family-pilot-v1', 'four-family review required')
    judgments = cert['adjudications']
    require(isinstance(judgments,dict) and set(judgments)=={c['id'] for c in cases},
            'every assigned row requires a secondary adjudication')
    result = compiler().compile_panel(schedule, review, runs, synthetic=synthetic)
    directories = {r.name:r for r in runs}
    for case, row in zip(cases,result['rows'],strict=True):
        row.update(adjudicate(case, row, judgments[row['case_id']], directories.get(row['run']), synthetic=synthetic))
    counts = []
    for arm in development_panel.fixtures.LABELS:
        subset = [r for r in result['rows'] if r['notice_condition']==arm]
        for field, levels in (('information_use', USE), ('answer_correctness', CORRECTNESS)):
            observed = Counter(r[field] for r in subset)
            counts.append(dict(arm=arm, outcome=field, assigned=len(subset),
                               counts={level:observed[level] for level in levels}))
    result['analysis']['secondary_descriptive_counts'] = counts
    result['analysis']['analysis_scope'] = 'four-family-pilot-v1'
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--schedule',required=True,type=Path)
    parser.add_argument('--review',required=True,type=Path)
    parser.add_argument('--run',required=True,type=Path,action='append')
    parser.add_argument('--output',required=True,type=Path)
    args = parser.parse_args()
    result = compile_four(args.schedule,args.review,args.run)
    with args.output.open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write('\n')
