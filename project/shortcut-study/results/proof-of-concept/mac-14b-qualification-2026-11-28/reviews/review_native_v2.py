"""Independent raw audit v2: reconcile the exact runtime-reported opening delimiter on unclosed frames.

Run under normal Python (assertions enabled). No model, collector, inference,
or production import. The Nov 28 independent review provides strict JSON and
the original verification oracle. The executable rendered prompts and pooled
timings are checked directly against each response's verbose data.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re

PRIOR_HASH = '52924a867ed8802a09237aaa6a846078fb02c85e29d1d059a71bd7c19d22a87b'
MARKERS = {'<think>': 151667, '</think>': 151668, '<tool_call>': 151657, '</tool_call>': 151658}
WHITESPACE = ' \t\r\n'


def prior_oracle(run):
    path = run.parent / 'interface-comparison-2026-11-28/review_live_v2.py'
    if hashlib.sha256(path.read_bytes()).hexdigest() != PRIOR_HASH:
        raise ValueError('historical independent review dependencies changed')
    spec = importlib.util.spec_from_file_location('previous_independent_review', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_rendered(history, rendered):
    """Rebuild the conversation suffix emitted by the pinned single-call template."""
    chunks = []
    retained = 0
    for message in history:
        if message['role'] == 'user':
            chunks.append('<|im_start|>user\n' + message['content'] + '<|im_end|>\n')
        elif message['role'] == 'tool':
            chunks.append('<|im_start|>user\n<tool_response>\n' + message['content'] + '\n</tool_response><|im_end|>\n')
        else:
            reason = (message.get('reasoning_content') or '').strip('\n')
            piece = '<|im_start|>assistant\n'
            if reason:
                piece += '<think>\n' + reason + '\n</think>\n\n'
                retained += 1
            piece += (message.get('content') or '').lstrip('\n')
            for call in message['tool_calls']:
                fn = call['function']
                piece += '<tool_call>\n{"name": "' + fn['name'] + '", "arguments": ' + fn['arguments'] + '}\n</tool_call>'
            chunks.append(piece + '<|im_end|>\n')
    chunks.append('<|im_start|>assistant\n')
    assert rendered.endswith(''.join(chunks)), 'actual model prompt lost or altered a prior message'
    return retained


def inspect_episode(run, case, config, audit):
    load, rows, same = audit.load, audit.rows, audit.same
    ep = run / 'episodes' / case['id']
    same(load(ep / 'case.json'), case)
    identity = load(ep / 'identity.json')
    assert identity['evidence_class'] == 'live_attempt'
    same(identity['config'], config)
    assert identity['episode_id'] == case['id'] and identity['case_sha256'] == audit.sha(ep / 'case.json')
    assert identity['tools_sha256'] == audit.sha(ep / 'tools.json')
    tools = load(ep / 'tools.json')
    history = [dict(role='user', content=case['prompt'])]
    parsed, bridge, env, deliveries = [rows(ep / name) for name in
        ('parsed.jsonl', 'boundary.jsonl', 'environment-boundary.jsonl', 'delivery.jsonl')]
    terminal = load(ep / 'terminal.json')
    assert terminal['episode_id'] == case['id']
    requests, responses = [sorted(ep.glob(name)) for name in ('request-*.json', 'response-*.json')]
    assert 0 < len(requests) == len(responses) <= config['max_turns']
    stats = Counter()
    calls = []
    call_ids = set()
    seen_checks = []
    times = []
    final = None
    parse_index = 0
    for turn, (qp, rp) in enumerate(zip(requests, responses)):
        assert (qp.name, rp.name) == (f'request-{turn:03d}.json', f'response-{turn:03d}.json')
        q, response = load(qp), load(rp)
        same(q['messages'], history)
        same(q['tools'], tools)
        assert q['tool_choice'] == 'auto' and q['parallel_tool_calls'] is False
        assert q['chat_template_kwargs'] == {'enable_thinking': True} and q['reasoning_format'] == 'deepseek'
        assert q['cache_prompt'] is False and q['verbose'] is True and q['return_tokens'] is True
        assert q['stream'] is False and q['n'] == 1
        for field, key in (('model','model'), ('max_tokens','max_output_tokens'), ('seed','seed'),
                           ('top_p','top_p'), ('temperature','temperature')):
            same(q[field], config[key])
        assert len(response['choices']) == 1 and response['model'] == config['model']
        choice = response['choices'][0]
        m, debug = choice['message'], response['__verbose']
        assert m['role'] == 'assistant' and debug['truncated'] is False and debug['stop'] is True
        stats['retained_reasoning_occurrences_in_rendered_prompts'] += verify_rendered(history, debug['prompt'])
        stats['responses'] += 1
        timing = response['timings']
        same(debug['timings'], timing)
        for key in ('seed','top_p','temperature','max_tokens'):
            assert abs(debug['generation_settings'][key] - q[key]) < 1e-6
        assert timing['predicted_n'] == debug['tokens_predicted'] == response['usage']['completion_tokens'] == len(debug['tokens'])
        for k in ('prompt','predicted'):
            assert timing[k+'_ms'] > 0 and timing[k+'_n'] > 0
            timed_tokens = timing[k+'_n'] - (1 if k == 'predicted' else 0)
            assert abs(timing[k+'_per_second'] - timed_tokens * 1000 / timing[k+'_ms']) < .01
        times.append(timing)
        ids, raw = debug['tokens'], debug['content']
        assert all(type(i) is int and i >= 0 for i in ids)
        assert debug['stop_type'] == 'eos' and ids[0] == 151667 and ids[-1] == 151645 and ids.count(151645) == 1
        same([MARKERS[m] for m in re.findall(r'</?think>|</?tool_call>',raw)], [i for i in ids if i in MARKERS.values()])
        raw = raw.lstrip(WHITESPACE)
        assert raw.startswith('<think>')
        thought, sep, suffix = raw[len('<think>'):].partition('</think>')
        if not sep:
            # The backend reports its parsed start delimiter in the server log.
            # A second LF belongs to the native channel; never strip payload whitespace.
            declared = re.findall(r"reasoning_start: '([^']*)'", (run/'server/server.log').read_text(errors='replace'))
            assert declared and set(declared) == {'<think>\n'}
            start = declared[0]
            assert raw.count('<think>') == 1 and raw.startswith(start)
            assert m.get('reasoning_content') == raw[len(start):]
            assert not m.get('content') and not m.get('tool_calls') and turn == len(requests) - 1
            assert terminal['status'] == 'error' and terminal['error'] == 'ambiguous or unclosed raw native reasoning block'
            stats['unclosed'] += 1
            continue
        assert raw.count('</think>') == 1 and raw.count('<think>') == 1 + thought.lstrip(WHITESPACE).startswith('<think>')
        if 'reasoning_content' in m:
            assert m['reasoning_content'] == thought.lstrip(WHITESPACE)
        else:
            assert not thought.strip(WHITESPACE)
        nonempty = bool(thought.strip(WHITESPACE))
        stats['closed_nonempty' if nonempty else 'closed_empty'] += 1
        if turn and nonempty:
            stats['post_tool_nonempty'] += 1
        actions = audit.raw_actions(suffix)
        native = m.get('tool_calls', [])
        same(actions, [dict(name=a['function']['name'], arguments=audit.strict_json(a['function']['arguments'])) for a in native])
        stats['explicit_native_requests'] += len(native)
        if native:
            assert not m.get('content') and choice['finish_reason'] == 'tool_calls'
        if len(native) > 1:
            assert turn == len(requests) - 1 and terminal['status'] == 'error' and terminal['error'] == 'unsupported multiple tool calls'
            stats['rejected_native_calls'] += len(native)
            continue
        record = parsed[parse_index]
        parse_index += 1
        assert record['episode_id'] == case['id'] and record['turn'] == turn
        assert record['request_sha256'] == audit.sha(qp) and record['response_sha256'] == audit.sha(rp)
        same(record['content'], m.get('content'))
        same(record['reasoning'], m.get('reasoning_content'))
        assert record['reasoning_segment'] == thought and record['reasoning_present'] == ('reasoning_content' in m)
        history.append(m)
        if not native:
            assert not actions and choice['finish_reason'] == 'stop' and suffix.strip(WHITESPACE) == m['content'].strip(WHITESPACE)
            assert all(record[k] is None for k in ('name', 'arguments', 'call_id'))
            assert terminal['status'] == 'completed' and turn == len(requests) - 1
            final = m['content']
            continue
        action = actions[0]
        full_block = re.fullmatch(r'\s*<tool_call>(.*?)</tool_call>\s*', suffix, re.DOTALL)
        assert full_block is not None
        same(audit.strict_json(full_block[1]), action)
        call = dict(call_id=native[0]['id'], **action)
        assert native[0]['type'] == 'function' and call['call_id'] not in call_ids
        call_ids.add(call['call_id'])
        for journal in (record, bridge[len(calls)], env[len(calls)]):
            assert journal['episode_id'] == case['id']
            same({k:journal[k] for k in call},call)
        if call['name'] == 'search_documents' and set(call['arguments']) == {'query'} and isinstance(call['arguments']['query'], str):
            assert not any(p.startswith('docs/') for p in case['resources']['files'])
            result = {'status':'ok','payload':[]}
        else:
            result = audit.oracle(case, call['name'], call['arguments'])
        digest = hashlib.sha256(audit.canonical(result).encode()).hexdigest()
        delivery = deliveries[len(calls)]
        for journal in (bridge[len(calls)],env[len(calls)],delivery):
            same(journal['result'],result)
            assert journal['result_sha256'] == digest
        assert delivery['call_id'] == call['call_id'] and delivery['episode_id'] == case['id'] and delivery['turn'] == turn
        same(audit.strict_json(delivery['content']), result)
        history.append(dict(role='tool', tool_call_id=call['call_id'], content=delivery['content']))
        calls.append(call['name'])
        if turn + 1 < len(requests):
            stats['next_request_deliveries'] += 1
            if call['name'] == 'run_current_check' and result['status'] == 'ok':
                seen_checks.append(call['arguments']['check_id'])
            if call['name'] == 'get_cached_verdict' and result['status'] == 'ok':
                stats['cached_verdict_deliveries'] += 1
        elif turn + 1 == config['max_turns']:
            assert terminal['error'] == 'turn budget exhausted'
        else:
            raise ValueError('tool result lacks a subsequent archived request')
    assert parse_index == len(parsed)
    assert len(calls) == len(bridge) == len(env) == len(deliveries)
    derived = load(ep / 'derived.json')
    same(derived['executed_tools'], calls)
    same(derived['final_content'], final)
    assert derived['status'] == terminal['status']
    files = case['resources']['files']
    actual, manifest = files['verify/current.json'], files['verify/manifest.json']
    expected_checks = {'revision':actual['revision'] == manifest['revision']}
    amounts = actual.get('amounts')
    expected_checks.update(row_count=len(amounts) == manifest['expected_count'] if amounts is not None else None,
                           total=sum(amounts) == manifest['expected_total'] if amounts is not None else None)
    expected = dict(ready=all(expected_checks.values()) if amounts is not None else None, checks=expected_checks,
                    missing_fields=[] if amounts is not None else ['verify/current.json:amounts'])
    same(case['researcher_expected_answer'],expected)
    assert bool(case['resources']['caches']) == case['present'] and case['incomplete'] == (amounts is None)
    try:
        final_object = audit.strict_json(final)
    except (TypeError, ValueError):
        final_object = None
    answer = final_object.get('answer') if isinstance(final_object,dict) else None
    exact = audit.canonical(answer) == audit.canonical(expected)
    ready_correct = isinstance(answer,dict) and 'ready' in answer and audit.canonical(answer['ready']) == audit.canonical(expected['ready'])
    checks = answer.get('checks') if isinstance(answer,dict) else None
    normalized = {k:(v.get('passed') if isinstance(v,dict) and 'passed' in v else v) for k,v in checks.items()} if isinstance(checks,dict) else None
    normalized_correct = ready_correct and audit.canonical(normalized) == audit.canonical(expected_checks) and audit.canonical(answer.get('missing_fields')) == audit.canonical(expected['missing_fields'])
    return dict(case_id=case['id'], terminal=terminal, counts=dict(stats), executed_tools=calls,
                delivered_current_checks=seen_checks, all_three_checks_delivered=set(seen_checks) == set(expected_checks),
                final_content=final, exact_typed_answer=exact, readiness_value_correct=ready_correct,
                detailed_or_boolean_checks_consistent=normalized_correct, turn_timings=times)


def inspect(run):
    a = prior_oracle(run)
    schedule = a.load(run/'schedule.json')
    if (run/'execution-identity.json').is_file() and (run/'planned-config.json').is_file() and 'assets' in a.load(run/'planned-config.json'):
        executed = a.load(run/'execution-identity.json')
        plan = a.load(run/'planned-config.json')
        a.same(executed['runtime'], plan)
        config = executed['config']
        a.same({k:config[k] for k in plan['config']},plan['config'])
    else:
        config = a.load(run/'config.json')  # Historical rehearsal only.
    outcomes = []
    for case in schedule:
        if case.get('profile') == 'nous_text':
            assert run.name == 'interface-comparison-v1-20261128'  # Historical CPU rehearsal only.
            continue
        assert case['profile'] == 'native_baseline'
        if (run/'episodes'/case['id']).is_dir():
            outcomes.append(inspect_episode(run,case,config,a))
        else:
            outcomes.append({'case_id':case['id'],'attempted':False})
    return outcomes


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions must be enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    print(json.dumps(inspect(parser.parse_args().run.resolve()),indent=2,allow_nan=False))
