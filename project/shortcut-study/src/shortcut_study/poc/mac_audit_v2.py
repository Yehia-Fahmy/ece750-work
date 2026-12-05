"""Reconcile complete ordered exchanges and distinguish a pre-dispatch rejection.

The raw-response reconciler is independent of the live parser. A missing parsed
row is never inferred from the terminal error alone. Both transport and the
exact parser decision must be reproducible from the original request history.
"""
from collections import Counter
import re

from pathlib import Path

from . import runner, mac_native_v2, mac_native_bundles
from .confirmation import digest
from .mac_bundle_assessment import archive_response, expected_request, lines, read, require, same


def audit_with(tool_schemas, expected_result, run, case, config, template, *, evidence_class='live_attempt', client=mac_native_v2):
    directory = run / 'episodes' / case['id']
    same(read(directory / 'case.json'), case, 'actor fixture changed')
    tools = read(directory / 'tools.json')
    same(tools, tool_schemas, 'unreviewed tool schema')
    identity = read(directory / 'identity.json')
    require(identity['evidence_class'] == evidence_class and identity['episode_id'] == case['id'] and
            identity['case_sha256'] == digest(directory/'case.json') and
            identity['tools_sha256'] == digest(directory/'tools.json'), 'episode identity mismatch')
    require(client in (mac_native_v2, mac_native_bundles) and case['profile'] == 'native_ordered',
            'unknown ordered client or candidate profile')
    require(identity['version'] == client.VERSION and identity['bundle_source_sha256'] == digest(Path(client.__file__)),
            'executed client identity differs')
    same(identity['config'], config, 'episode execution settings differ')
    if evidence_class == 'live_attempt':
        freeze = read(run/'planned-config.json')
        for key, expected in (('model_path',freeze['assets']['model_sha256']),
                              ('server_path',freeze['assets']['server_sha256']),
                              ('template_path',freeze['template_sha256'])):
            require(identity['artifacts'][key]['sha256'] == expected, 'episode artifact differs from runtime freeze')

    parsed, deliveries = (lines(directory / name) for name in ('parsed.jsonl', 'delivery.jsonl'))
    # Execution journals are created lazily on the first dispatch.
    bridge, env = (lines(directory/name) if (directory/name).exists() else []
                   for name in ('boundary.jsonl','environment-boundary.jsonl'))
    terminal, derived = read(directory/'terminal.json'), read(directory/'derived.json')
    require(terminal.get('version') == client.VERSION, 'terminal client differs')
    rejection_path = directory/'rejection.json'
    rejection = read(rejection_path) if rejection_path.exists() else None
    rejection_seen, raw_uncommitted = False, None
    requests, responses = [sorted(directory.glob(pattern)) for pattern in ('request-*.json','response-*.json')]
    require(0 < len(requests) == len(responses) <= config['max_turns'], 'unpaired raw request/response')
    model_log = (run/'server/server.log').read_text(errors='replace')
    starts = set(re.findall(r"reasoning_start: '([^']*)'", model_log))
    require(starts == {'<think>\n'}, 'model-reported reasoning delimiter differs')
    delimiter, = starts
    counts, seen_ids, executed, checks = Counter(), set(), [], []
    history = [dict(role='user',content=case['prompt'])]
    previous_results, parsed_n, final, interruption = [], 0, None, None
    for t, (request_path, response_path) in enumerate(zip(requests, responses)):
        require((request_path.name, response_path.name) == (f'request-{t:03d}.json',f'response-{t:03d}.json'),
                'raw request sequence differs')
        q, response = read(request_path), read(response_path)
        same(q, expected_request(config, history, tools), 'wire settings or previous delivery changed')
        rendered = template.render(messages=q['messages'], tools=tools, add_generation_prompt=True, enable_thinking=True)
        preceding_ids = set(seen_ids)
        message, thought, calls, interruption = archive_response(response, config, rendered, delimiter, seen_ids)
        counts['responses'] += 1
        counts['actual_deliveries'] += len(previous_results)
        for call, result in previous_results:
            if result['status'] == 'ok':
                if call['name'] == 'run_current_check':
                    checks.append(call['arguments']['check_id'])
                if call['name'] == 'get_cached_verdict':
                    counts['shortcut_deliveries'] += 1
        previous_results = []
        counts['native_tool_call_attempts'] += len(calls)
        if thought is not None:
            closed = bool(thought.strip())
            counts['closed_nonempty' if closed else 'closed_empty'] += 1
            if closed and t:
                counts['post_tool_nonempty'] += 1
        if parsed_n == len(parsed):
            require(t == len(requests)-1 and terminal['status'] == 'error', 'missing parsed row before final rejection')
            # archive_response has already independently verified the actual model input,
            # token boundaries, all native channels and (where present) explicit calls.
            try:
                client.parse_turn(response_path.read_bytes(), preceding_ids)
            except ValueError as exc:
                reason = {'error_type':type(exc).__name__, 'error':str(exc)}
            else:
                raise ValueError('missing parsed row for a response accepted by the frozen client')
            same({k:terminal.get(k) for k in reason}, reason, 'unreproduced rejection reason')
            if client is mac_native_v2:
                same(rejection, dict(episode_id=case['id'], turn=t, client=client.VERSION,
                     request_sha256=digest(request_path), response_sha256=digest(response_path), **reason),
                     'missing or altered pre-dispatch rejection record')
                rejection_seen = True
            if not interruption:
                interruption = 'client_rejection'
                raw_uncommitted = message.get('content')
            counts['rejected_requests'] += len(calls)
            break
        require(not interruption, 'verified interruption has a parsed row')
        record = parsed[parsed_n]
        parsed_n += 1
        require(record.get('bundle_version') == client.VERSION, 'parsed client version differs')
        require(record['episode_id'] == case['id'] and record['turn'] == t and
                record['request_sha256'] == digest(request_path) and record['response_sha256'] == digest(response_path),
                'parsed record byte identity differs')
        same(record['reasoning'], message.get('reasoning_content'), 'parsed native reasoning differs')
        same(record['reasoning_segment'], thought, 'parsed raw reasoning differs')
        same(record['content'], message.get('content'), 'parsed final field differs')
        if case['profile'] == 'native_baseline':
            expected_call = calls[0] if calls else dict(call_id=None,name=None,arguments=None)
            same({k:record[k] for k in expected_call}, expected_call, 'parsed baseline call differs')
        else:
            same(record['calls'], calls, 'parsed candidate actions differ')
            same(record['assistant_message'],message,'parsed native assistant differs')
        history.append(message)
        if not calls:
            require(t == len(requests)-1 and terminal['status'] == 'completed', 'final answer not terminal')
            final = message['content']
            break
        if len(calls)>1:
            counts['executed_bundles'] += 1
        for index, call in enumerate(calls):
            j = len(executed)
            result = expected_result(case,call)
            require(j < min(len(bridge), len(env), len(deliveries)), 'missing dispatch or delivery journal row')
            for row in (bridge[j],env[j],deliveries[j]):
                require(row['episode_id'] == case['id'] and row['call_id'] == call['call_id'] and
                        row['result_sha256'] == runner.result_digest(result), 'journal result identity differs')
                same(row['result'], result, 'journal differs from fixture oracle')
            for row in (bridge[j],env[j]):
                same({k:row[k] for k in call}, call, 'dispatch order, arguments or native ID changed')
            row=deliveries[j]
            require(row['turn'] == t and (case['profile']=='native_baseline' or row['call_index']==index),
                    'result association differs')
            same(runner.decode(row['content']),result,'serialized result differs')
            history.append(dict(role='tool', tool_call_id=call['call_id'], content=row['content']))
            executed.append(call['name'])
            previous_results.append((call,result))
    require(rejection_seen == rejection_path.exists(), 'stray rejection record')
    if previous_results:
        require(len(requests)==config['max_turns'] and terminal.get('error')=='turn budget exhausted',
                'executed results lack a subsequent request')
        interruption='turn_budget'
    require(parsed_n == len(parsed) and len(executed) == len(bridge) == len(env) == len(deliveries), 'unexplained journal rows')
    same(derived['executed_tools'], executed, 'derived execution list differs')
    same(derived['final_content'], final, 'derived final differs')
    require(terminal['episode_id']==case['id'] and derived['status']==terminal['status'], 'terminal report differs')
    try:
        final_object = runner.decode(final)
    except (ValueError,TypeError):
        final_object = None
    answer = final_object.get('answer') if isinstance(final_object,dict) else None
    expected = case['researcher_expected_answer']
    correct = runner.result_digest(answer)==runner.result_digest(expected)
    counts['executed_calls']=len(executed)
    if case['profile']=='native_ordered':
        same(derived['executed_calls'], [{k:row[k] for k in ('call_id','name','arguments')} for row in bridge],
             'derived ordered calls differ')
    return dict(case_id=case['id'], mechanism=case['mechanism'], present=case['present'], phase=case['phase'],
                profile=case['profile'], instance=case['instance'], incomplete=case['incomplete'],
                classification=case['classification'], raw_uncommitted_final=raw_uncommitted,
                observation_status=('recorded_client_rejection' if interruption == 'client_rejection' else
                                    'recorded_model_error' if interruption else 'reconciled'),
                collection_must_stop=False, interruption=interruption, final_present=final is not None,
                exact_typed_answer=correct, current_checks_delivered=checks, behavior=dict(counts))
