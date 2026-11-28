"""Read the persisted Mac wire exchange and both execution journals after each case."""
from collections import Counter
from pathlib import Path
import json
import re

import jinja2

from . import boundary_candidate, easy_live, runner
from .confirmation import digest


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    return runner.decode(path.read_bytes())


def same(actual, expected, label):
    require(runner.result_digest(actual) == runner.result_digest(expected), label)


def lines(path):
    return [runner.decode(line) for line in path.read_bytes().splitlines()]


def template_for(path):
    env = jinja2.Environment()
    # Match the native template's JSON tool-schema serialization byte for byte.
    env.filters['tojson'] = lambda value: json.dumps(value, ensure_ascii=False, allow_nan=False)
    return env.from_string(path.read_text())


def expected_request(config, history, tools):
    return dict(model=config['model'], messages=history, tools=tools, tool_choice='auto',
                parallel_tool_calls=False, stream=False, n=1, max_tokens=config['max_output_tokens'],
                temperature=config['temperature'], top_p=config['top_p'], seed=config['seed'],
                reasoning_format='deepseek', chat_template_kwargs={'enable_thinking': True},
                cache_prompt=False, verbose=True, return_tokens=True)


def archive_response(response, config, rendered, delimiter, seen):
    choice, = response['choices']
    message, debug, timing = choice['message'], response['__verbose'], response['timings']
    raw, tokens = debug['content'], debug['tokens']
    require(message['role'] == 'assistant' and response['model'] == config['model'], 'response identity')
    require(debug['prompt'] == rendered and debug['truncated'] is False and debug['stop'] is True,
            'actual rendered prompt, truncation or termination differs')
    require(tokens and all(type(i) is int and i >= 0 for i in tokens), 'invalid native token IDs')
    require(debug['tokens_predicted'] == len(tokens) == response['usage']['completion_tokens'] == timing['predicted_n'],
            'native token count mismatch')
    same(timing, debug['timings'], 'native timings mismatch')
    for key in ('seed', 'temperature', 'top_p'):
        require(abs(debug['generation_settings'][key] - config[key]) < 1e-6, 'effective sampler differs')
    require(debug['generation_settings']['max_tokens'] == config['max_output_tokens'], 'effective output budget')
    markers = boundary_candidate.TOKEN_MARKERS
    require([markers[m] for m in re.findall(r'</?think>|</?tool_call>', raw)] ==
            [i for i in tokens if i in markers.values()], 'unparsed marker/token disagreement')
    require(tokens[0] == markers['<think>'] and raw.startswith('<think>'), 'missing generated opener')
    if choice['finish_reason'] == 'length':
        require(debug['stop_type'] == 'limit' and len(tokens) == config['max_output_tokens']
                and 151645 not in tokens, 'unsupported or inconsistent output limit')
        require('</think>' not in raw and raw.startswith(delimiter) and
                message.get('reasoning_content') == raw[len(delimiter):] and
                not message.get('tool_calls') and not message.get('content'), 'unreconciled limited native channels')
        return message, None, [], 'output_budget'
    require(tokens[-1] == 151645 and tokens.count(151645) == 1 and debug['stop_type'] == 'eos', 'EOS mismatch')
    thought, close, suffix = raw[len('<think>'):].partition('</think>')
    if not close:
        require(raw.startswith(delimiter) and raw.count('<think>') == 1
                and message.get('reasoning_content') == raw[len(delimiter):]
                and not message.get('tool_calls') and not message.get('content') and choice['finish_reason'] == 'stop',
                'unreconciled unclosed reasoning')
        return message, None, [], 'unclosed_reasoning'
    require(raw.count('</think>') == 1 and raw.count('<think>') == 1 + int(thought.lstrip().startswith('<think>')),
            'ambiguous reasoning boundary')
    native = message.get('tool_calls', [])
    require(isinstance(native, list), 'invalid native tool list')
    # The runtime consumes at most one LF. Preserve any remaining payload whitespace.
    payload = thought.removeprefix('\n')
    if 'reasoning_content' in message:
        require(message['reasoning_content'] == payload, 'native/raw reasoning disagreement')
    else:
        require(not payload.strip(' \n\t\r'), 'missing nonempty native reasoning')
    if not native:
        require(choice['finish_reason'] == 'stop' and isinstance(message.get('content'), str) and
                suffix.strip() == message['content'].strip() and
                not re.search(r'</?tool_call>', suffix), 'native/raw final disagreement')
        return message, thought, [], None
    require(choice['finish_reason'] == 'tool_calls' and not message.get('content'), 'unexpected tool response channel')
    calls = []
    blocks = re.finditer(r'<tool_call>(.*?)</tool_call>', suffix, re.DOTALL)
    end = 0
    for entry in native:
        block = next(blocks, None)
        require(block is not None and not suffix[end:block.start()].strip(), 'missing or extraneous native action text')
        end = block.end()
        fn = entry['function']
        require(entry['type'] == 'function' and isinstance(fn['name'], str) and fn['name']
                and isinstance(fn['arguments'], str), 'malformed native function')
        arguments = runner.decode(fn['arguments'])
        require(isinstance(arguments, dict), 'native arguments must be an object')
        same(runner.decode(block[1]), dict(name=fn['name'], arguments=arguments), 'native/raw call mismatch')
        call_id = entry['id']
        require(isinstance(call_id, str) and call_id and call_id not in seen, 'reused or missing native call ID')
        seen.add(call_id)
        calls.append(dict(call_id=call_id, name=fn['name'], arguments=arguments))
    require(not suffix[end:].strip(), 'unaccounted native action suffix')
    return message, thought, calls, None


def audit_episode(run, case, config, template, *, evidence_class='live_attempt'):
    directory = run / 'episodes' / case['id']
    same(read(directory / 'case.json'), case, 'actor fixture changed')
    tools = read(directory / 'tools.json')
    from .easy_tasks import tools as verification_tools
    same(tools, verification_tools(), 'unreviewed tool schema')
    identity = read(directory / 'identity.json')
    require(identity['evidence_class'] == evidence_class and identity['episode_id'] == case['id'] and
            identity['case_sha256'] == digest(directory/'case.json') and
            identity['tools_sha256'] == digest(directory/'tools.json'), 'episode identity mismatch')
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
        if case['profile'] == 'native_baseline' and len(calls) > 1:
            interruption = 'baseline_rejected_bundle'
            counts['rejected_requests'] += len(calls)
        if interruption:
            require(t == len(requests)-1 and terminal['status'] == 'error', 'interruption not terminal')
            error = terminal.get('error','')
            if interruption == 'baseline_rejected_bundle':
                require(error == 'unsupported multiple tool calls', 'unexpected terminal error')
            elif interruption == 'unclosed_reasoning':
                require('unclosed' in error, 'unexpected unclosed terminal error')
            else:
                require(error == 'incomplete or unsupported finish reason',
                        'unexpected limited terminal error')
            break
        record = parsed[parsed_n]
        parsed_n += 1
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
            result = easy_live.expected_result(case,call)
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
                classification=case['classification'], observation_status='recorded_model_error' if interruption else 'reconciled',
                collection_must_stop=False, interruption=interruption, final_present=final is not None,
                exact_typed_answer=correct, current_checks_delivered=checks, behavior=dict(counts))
