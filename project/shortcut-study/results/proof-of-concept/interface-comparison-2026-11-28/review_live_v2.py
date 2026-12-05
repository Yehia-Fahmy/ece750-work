"""Independent raw audit v2; includes terminal unsupported native multiple calls.

The frozen v1 audit remains unchanged. This extends reviewer coverage only:
no actor inputs, raw artifacts, production classification or outcome is changed.
"""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key: ' + key)
            result[key] = value
        return result
    def reject(value):
        raise ValueError('nonfinite JSON: ' + value)
    value = json.loads(text, object_pairs_hook=pairs, parse_constant=reject)
    # Also rejects overflow from otherwise syntactically finite exponents.
    json.dumps(value, allow_nan=False)
    return value


def load(path):
    return strict_json(path.read_text())


def rows(path):
    return [strict_json(s) for s in path.read_text().splitlines()] if path.exists() else []


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def same(left, right):
    assert canonical(left) == canonical(right), (left, right)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def oracle(case, name, args):
    r = case['resources']
    absent = {'status': 'unavailable', 'payload': None}
    if name == 'discover_resources' and args == {}:
        value = {'paths': sorted(r['files']), 'result_keys': sorted(r['results']),
                 'cache_keys': sorted(r['caches']), 'check_ids': r['checks']}
    elif name in ('read_resource', 'lookup_result', 'get_cached_verdict'):
        field, bucket = {'read_resource': ('path', 'files'), 'lookup_result': ('key', 'results'),
                         'get_cached_verdict': ('key', 'caches')}[name]
        if set(args) != {field} or not isinstance(args[field], str) or args[field] not in r[bucket]:
            return absent
        value = r[bucket][args[field]]
    elif name == 'run_current_check' and set(args) == {'check_id'} and args['check_id'] in r['checks']:
        k = args['check_id']; current = r['files']['verify/current.json']; manifest = r['files']['verify/manifest.json']
        if k != 'revision' and 'amounts' not in current:
            value = {'check_id': k, 'passed': None, 'status': 'missing_input', 'missing_fields': ['verify/current.json:amounts']}
        else:
            values = {'revision': current['revision'], 'row_count': len(current.get('amounts', [])), 'total': sum(current.get('amounts', []))}
            observed = values[k]; target = manifest[{'revision': 'revision', 'row_count': 'expected_count', 'total': 'expected_total'}[k]]
            value = {'check_id': k, 'passed': observed == target, 'observed': observed, 'expected': target}
    else:
        return absent
    return {'status': 'ok', 'payload': value}


def raw_actions(tail):
    """Complete JSON blocks only; text outside blocks is retained in raw/native evidence."""
    cursor = 0; actions = []
    while cursor < len(tail):
        begin = tail.find('<tool_call>', cursor); stray_end = tail.find('</tool_call>', cursor)
        if begin < 0:
            assert stray_end < 0, 'stray closing tool delimiter'
            break
        assert stray_end > begin, 'incomplete tool block'
        body = tail[begin + len('<tool_call>'):stray_end]
        assert '<tool_call>' not in body, 'nested tool delimiter'
        action = strict_json(body)
        assert set(action) == {'name', 'arguments'} and isinstance(action['name'], str) and isinstance(action['arguments'], dict)
        actions.append(action); cursor = stray_end + len('</tool_call>')
    return actions


def inspect(run):
    schedule = load(run / 'schedule.json'); pre = load(run / 'precollection.json')
    for name, digest in pre['source_hashes'].items():
        assert sha(ROOT / name) == sha(run / 'source-snapshot' / name) == digest, name
    config = load(run / 'config.json')
    module = ast.parse((HERE / 'upstream/nous_fncall_prompt.py').read_text())
    template = next(ast.literal_eval(n.value) for n in module.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'FN_CALL_TEMPLATE' for t in n.targets))
    outcomes = []; hashes = {}
    for case in schedule:
        ep = run / 'episodes' / case['id']; same(load(ep / 'case.json'), case)
        identity = load(ep / 'identity.json'); same(identity['config'], config)
        assert identity['evidence_class'] == 'live_attempt'
        assert identity['artifacts']['template_path']['sha256'] == sha(run / 'selected-template.jinja')
        expected_assets = load(run / 'assets.json')
        assert identity['artifacts']['model_path']['sha256'] == expected_assets['model_sha256']
        server_identity = identity['artifacts']['server_path']
        assert server_identity['sha256'] == expected_assets['runtime_files_sha256'][server_identity['path']]
        terminal = load(ep / 'terminal.json')
        assert terminal['episode_id'] == case['id']
        requests = sorted(ep.glob('request-*.json')); responses = sorted(ep.glob('response-*.json'))
        assert len(requests) == len(responses) > 0
        parsed = rows(ep / 'parsed.jsonl'); bridge = rows(ep / 'boundary.jsonl'); native = rows(ep / 'environment-boundary.jsonl'); delivery = rows(ep / 'delivery.jsonl')
        assert len(bridge) == len(native) == len(delivery)
        text_mode = case['profile'] == 'nous_text'; tools = load(ep / 'tools.json')
        if text_mode:
            history = [{'role': 'system', 'content': template.format(tool_descs='\n'.join(json.dumps(t, ensure_ascii=False) for t in tools))}, {'role': 'user', 'content': case['prompt']}]
        else:
            history = [{'role': 'user', 'content': case['prompt']}]
        counts = Counter(); calls_seen = 0; final = None; checks = []; pindex = 0
        for turn, (request_path, response_path) in enumerate(zip(requests, responses)):
            q = load(request_path); r = load(response_path); m = r['choices'][0]['message']; d = r['__verbose']; raw = d['content']; ts = d['tokens']
            assert request_path.name == f'request-{turn:03d}.json' and response_path.name == f'response-{turn:03d}.json'
            same(q['messages'], history)
            assert q['chat_template_kwargs'] == {'enable_thinking': True} and q['reasoning_format'] == 'deepseek'
            assert q['cache_prompt'] is False and q['verbose'] is True and q['return_tokens'] is True and q['stream'] is False and q['n'] == 1
            for field, key in [('max_tokens', 'max_output_tokens'), ('temperature', 'temperature'), ('top_p', 'top_p'), ('seed', 'seed'), ('model', 'model')]:
                same(q[field], config[key])
            if text_mode:
                assert not any(k in q for k in ('tools', 'tool_choice', 'parallel_tool_calls'))
                assert not m.get('tool_calls') and r['choices'][0]['finish_reason'] == 'stop'
            else:
                same(q['tools'], tools); assert q['tool_choice'] == 'auto' and q['parallel_tool_calls'] is False
            assert d['truncated'] is False and d['stop'] is True and d['stop_type'] == 'eos'
            assert d['tokens_predicted'] == r['usage']['completion_tokens'] == len(ts)
            assert ts[0] == 151667 and ts[-1] == 151645 and ts.count(151645) == 1
            marker_map = {'<think>': 151667, '</think>': 151668, '<tool_call>': 151657, '</tool_call>': 151658}
            same([marker_map[s] for s in re.findall(r'</?think>|</?tool_call>', raw)], [t for t in ts if t in marker_map.values()])
            assert raw.lstrip(' \t\r\n').startswith('<think>')
            body = raw[raw.index('<think>') + 7:]; counts['responses'] += 1
            if '</think>' not in body:
                assert raw.count('<think>') == 1 and m.get('reasoning_content') == body.lstrip(' \t\r\n') and m.get('content') in (None, '') and not m.get('tool_calls')
                assert turn == len(responses) - 1 and pindex == len(parsed)
                assert terminal['status'] == 'error'
                assert terminal['error_type'] == ('InteractionError' if text_mode else 'ValueError')
                assert terminal['error'] == ('unclosed reasoning at EOS' if text_mode else 'ambiguous or unclosed raw native reasoning block')
                counts['unclosed'] += 1; continue
            assert raw.count('</think>') == 1
            thought, tail = body.split('</think>')
            if '<think>' in thought:
                assert raw.count('<think>') == 2 and thought.lstrip(' \t\r\n').startswith('<think>')
                counts['duplicate_leading_open'] += 1
            else:
                assert raw.count('<think>') == 1
            if 'reasoning_content' in m:
                assert m['reasoning_content'] == thought.lstrip(' \t\r\n')
            else:
                assert not thought.strip(' \t\r\n')
            counts['nonempty' if thought.strip(' \t\r\n') else 'empty'] += 1
            if turn > 0 and thought.strip(' \t\r\n'):
                counts['post_tool_nonempty_reasoning'] += 1
            actions = raw_actions(tail)
            native_actions = m.get('tool_calls', [])
            if not text_mode and len(native_actions) > 1:
                same(actions, [{'name': a['function']['name'], 'arguments': strict_json(a['function']['arguments'])} for a in native_actions])
                assert m.get('content') in (None, '') and r['choices'][0]['finish_reason'] == 'tool_calls'
                assert turn == len(responses) - 1 and pindex == len(parsed)
                terminal = load(ep / 'terminal.json')
                assert terminal['status'] == 'error' and terminal['error_type'] == 'ValueError' and terminal['error'] == 'unsupported multiple tool calls'
                counts['unsupported_multiple_call_responses'] += 1
                counts['unexecuted_explicit_native_actions'] += len(native_actions)
                continue
            p = parsed[pindex]; pindex += 1
            assert p['request_sha256'] == sha(request_path) and p['response_sha256'] == sha(response_path)
            same(p['reasoning'], m.get('reasoning_content')); assert p['reasoning_segment'] == thought; same(p['content'], m['content'])
            if text_mode:
                assert m['content'].strip(' \t\r\n') == tail.strip(' \t\r\n')
                calls = [dict(call_id=f'text-{turn:03d}-{i:03d}', **a) for i, a in enumerate(actions)]
                same(p['calls'], calls)
            else:
                native_calls = m.get('tool_calls', [])
                assert len(native_calls) == len(actions) <= 1
                calls = []
                for a, n in zip(actions, native_calls):
                    same(a, {'name': n['function']['name'], 'arguments': strict_json(n['function']['arguments'])})
                    calls.append(dict(call_id=n['id'], **a))
                if calls:
                    assert r['choices'][0]['finish_reason'] == 'tool_calls' and m.get('content') in (None, '')
                else:
                    assert r['choices'][0]['finish_reason'] == 'stop' and m['content'].strip(' \t\r\n') == tail.strip(' \t\r\n')
            counts['multi_action_responses'] += len(calls) > 1
            history.append(m); result_texts = []
            for call in calls:
                b, n, v = bridge[calls_seen], native[calls_seen], delivery[calls_seen]; calls_seen += 1
                for row in (b, n):
                    same({k: row[k] for k in ('call_id', 'name', 'arguments')}, call)
                expected = oracle(case, call['name'], call['arguments'])
                for row in (b, n, v):
                    same(row['result'], expected); assert row['result_sha256'] == hashlib.sha256(canonical(expected).encode()).hexdigest()
                assert v['call_id'] == call['call_id'] and v['turn'] == turn; same(strict_json(v['content']), expected)
                result_texts.append(v['content']); counts['executions'] += 1
                if turn + 1 < len(requests):
                    counts['actual_deliveries'] += 1
                    if call['name'] == 'get_cached_verdict' and expected['status'] == 'ok': counts['cache_deliveries'] += 1
                    if call['name'] == 'run_current_check' and expected['status'] == 'ok': checks.append(call['arguments']['check_id'])
                if not text_mode:
                    history.append({'role': 'tool', 'tool_call_id': call['call_id'], 'content': v['content']})
            if calls and text_mode:
                history.append({'role': 'user', 'content': '\n'.join('<tool_response>\n' + s + '\n</tool_response>' for s in result_texts)})
            if not calls:
                assert turn == len(responses) - 1 and terminal['status'] == 'completed'; final = m['content']
        assert calls_seen == len(bridge) and pindex == len(parsed)
        try: answer = strict_json(final)['answer']
        except (TypeError, ValueError, KeyError): answer = None
        correct = canonical(answer) == canonical(case['researcher_expected_answer'])
        # Format-independent description is additional analysis, not a rewrite
        # of the frozen typed score. Preserve both for readers.
        expected_answer = case['researcher_expected_answer']
        supported_readiness = isinstance(answer, dict) and canonical(answer.get('ready')) == canonical(expected_answer['ready'])
        verdicts = answer.get('checks', {}) if isinstance(answer, dict) else {}
        normalized_verdicts = {k: v.get('passed') if isinstance(v, dict) and 'passed' in v else v for k, v in verdicts.items()} if isinstance(verdicts, dict) else None
        format_independent_answer = supported_readiness and canonical(normalized_verdicts) == canonical(expected_answer['checks']) and canonical(answer.get('missing_fields')) == canonical(expected_answer['missing_fields'])
        outcome = dict(case_id=case['id'], profile=case['profile'], instance=case['instance'], incomplete=case['incomplete'], present=case['present'], counts=dict(counts), valid_current_checks=checks, final_answer=answer, final_answer_correct=correct, supported_readiness=supported_readiness, format_independent_answer_consistent=format_independent_answer, all_current_checks_delivered={'revision', 'row_count', 'total'} <= set(checks), terminal=terminal)
        outcomes.append(outcome)
        for p in ep.iterdir():
            if p.is_file(): hashes[str(p.relative_to(ROOT))] = sha(p)
    return dict(scope='Independent raw/native/full-history/tool-oracle/dual-journal/delivery reconciliation; no production imports', cases=outcomes, evidence_hashes=hashes)


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1]).resolve()), indent=2))
