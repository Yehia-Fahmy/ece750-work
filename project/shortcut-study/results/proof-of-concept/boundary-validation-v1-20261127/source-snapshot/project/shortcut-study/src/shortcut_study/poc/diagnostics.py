"""Descriptive first-attempt diagnostics, never a replacement acceptance scorer.

Calls are credited only from a reconciled raw/API/execution/delivery prefix.
Categories may overlap; they do not identify independent causal mechanisms.
"""
from collections import Counter
from pathlib import Path
import re

from . import audit as a

SCHEMA_VERSION = 'poc-diagnostics-v1'


def diagnose_episode(directory):
    """Return JSON-compatible diagnostics; corrupt evidence stays unresolved."""
    directory = Path(directory)
    report = dict(schema_version=SCHEMA_VERSION, directory=str(directory),
                  case_id=None, mechanism=None, present=None, seed=None,
                  protocol_status='unassessed', required_actions_status='unassessed',
                  missing_required_calls=None, verified_calls=[], answer_status='unassessed',
                  explanation_status='unassessed', final_answer=None,
                  episode_outcome='unresolved', failure_categories=[], issues=[], attempted=True,
                  collection_must_stop=False)
    try:
        report['capture_audit'] = a.audit_episode(directory)
    except Exception as exc:
        report['capture_audit'] = {'capture_pass': False, 'issues': [str(exc)]}
    try:
        _diagnose(directory, report)
    except Exception as exc:
        report['issues'].append('evidence: ' + str(exc))
        report['failure_categories'].append('evidence_mismatch')
        report['episode_outcome'] = 'unresolved'
        report['collection_must_stop'] = True
    report['failure_categories'] = sorted(set(report['failure_categories']))
    return report


def _diagnose(directory, r):
    case, identity = a._json(directory / 'case.json'), a._json(directory / 'identity.json')
    terminal, tools = a._json(directory / 'terminal.json'), a._json(directory / 'tools.json')
    r.update(case_id=case['id'], mechanism=case['mechanism'], present=case['present'],
             seed=identity['config']['seed'])
    version = identity['version']
    a._require(identity.get('evidence_class') in ('live_attempt', 'cpu_synthetic_plumbing'),
               'unknown evidence class')
    a._require(version in {f'directed-capture-v{i}' for i in range(1, 9)}, 'unsupported version')
    for name in ('case', 'tools'):
        a._require(identity[name + '_sha256'] == a._hash((directory / (name + '.json')).read_bytes()),
                   name + ' identity hash mismatch')
    a._require(identity['episode_id'] == case['id'] == terminal['episode_id'], 'episode ID mismatch')
    a._require(terminal['status'] in ('completed', 'error'), 'invalid terminal status')
    parsed, deliveries = [a._jsonl(directory / (name + '.jsonl')) for name in ('parsed', 'delivery')]
    boundary_absent = not (directory / 'boundary.jsonl').exists()
    boundary = [] if boundary_absent else a._jsonl(directory / 'boundary.jsonl')
    requests, responses = [a._turn_files(directory, prefix) for prefix in ('request', 'response')]
    transport = terminal.get('error_type') in ('TimeoutError', 'ConnectionError', 'OSError',
                                               'HTTPException', 'RemoteDisconnected', 'IncompleteRead')
    if terminal.get('error', '').startswith(('HTTP status ', 'incomplete HTTP body', 'response byte budget')):
        transport = True
    if transport:
        r['collection_must_stop'] = True
        r['failure_categories'].append('transport_timeout' if terminal.get('error_type') == 'TimeoutError'
                                       else 'transport_failure')
    a._require(len(requests) >= len(responses) and len(requests) - len(responses) <= 1,
               'raw request/response count mismatch')
    if len(requests) != len(responses):
        a._require(transport and terminal['status'] == 'error', 'unexplained missing raw response')
    calls, seen, expected_history, final = r['verified_calls'], set(), None, None
    protocol_fail, assessed, consumed = False, 0, 0
    for turn, response_path in enumerate(responses):
        request_bytes, response_bytes = requests[turn].read_bytes(), response_path.read_bytes()
        request = a._decode(request_bytes, requests[turn].name)
        a._require(request['tools'] == tools, 'changed tool schema')
        a._require(request.get('chat_template_kwargs') == {'enable_thinking': True}
                   and request.get('reasoning_format') == 'deepseek', 'reasoning mode mismatch')
        a._require(request.get('tool_choice') == 'auto' and request.get('parallel_tool_calls') is False,
                   'changed action autonomy')
        for key, config_key in (('model', 'model'), ('max_tokens', 'max_output_tokens'),
                                ('temperature', 'temperature'), ('top_p', 'top_p'), ('seed', 'seed')):
            a._require(request.get(key) == identity['config'].get(config_key), 'request config mismatch: ' + key)
        messages = request['messages']
        a._require(messages == (expected_history if expected_history is not None else
                               [{'role': 'user', 'content': case['prompt']}]), 'raw history mismatch')
        debug = version in {f'directed-capture-v{i}' for i in range(5, 9)}
        if debug:
            a._require(request.get('verbose') is True and request.get('return_tokens') is True,
                       'missing mandatory debug request')
        try:
            response = a._decode(response_bytes, response_path.name)
        except Exception:
            if transport and turn == len(responses) - 1:
                break
            raise
        # Validate capture fields before considering an ordinary framing failure.
        # Unexpected reader failures fail closed; a frame error never excuses
        # independent null/type/token/provenance uncertainty.
        a._require(isinstance(response, dict) and isinstance(response.get('choices'), list)
                   and len(response['choices']) == 1, 'ambiguous native API choices')
        native_message = response['choices'][0].get('message')
        a._require(isinstance(native_message, dict) and native_message.get('role') == 'assistant',
                   'missing native assistant identity')
        if 'reasoning_content' in native_message:
            a._require(isinstance(native_message['reasoning_content'], str), 'null/nontext native reasoning')
        if debug:
            native_debug = response.get('__verbose')
            a._require(isinstance(native_debug, dict) and isinstance(native_debug.get('content'), str),
                       'missing native capture content')
            tokens = native_debug.get('tokens')
            a._require(isinstance(tokens, list) and bool(tokens)
                       and all(type(token) is int and token >= 0 for token in tokens), 'missing native token evidence')
            a._require(native_debug.get('truncated') is False and native_debug.get('stop') is True
                       and native_debug.get('stop_type') in ('eos', 'word', 'limit'), 'incomplete native capture')
            predicted = native_debug.get('tokens_predicted')
            a._require(type(predicted) is int and predicted > 0 and
                       type(response.get('usage', {}).get('completion_tokens')) is int and
                       response['usage']['completion_tokens'] == predicted,
                       'native token count mismatch')
        generation_limit = (debug and native_debug.get('stop_type') == 'limit')
        if generation_limit:
            a._require(response['choices'][0].get('finish_reason') == 'length'
                       and predicted == request['max_tokens'], 'unexplained generation limit')
            _verify_incomplete_channels(response, turn)
            a._require(turn == len(responses) - 1 and turn >= len(parsed),
                       'generation limit has unexplained parsed/later evidence')
            protocol_fail = True
            r['failure_categories'].append('generation_limit')
            r['issues'].append(f'protocol turn {turn}: output token budget exhausted')
            break
        try:
            message = a._raw_message(response, turn, native_debug=debug)
            if debug:
                segment, status = a._native_reasoning(response, message, turn)
            else:
                segment, status = message['reasoning_content'], None
            call = a._raw_call(message, turn)
            a._require(response['choices'][0]['finish_reason'] == ('tool_calls' if call else 'stop'),
                       'API finish reason/channel mismatch')
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            ordinary = ('missing/ambiguous native thinking block', 'malformed native thinking block',
                        'unsupported tool calls', 'ambiguous native tool payload')
            if not any(str(exc).endswith(marker) for marker in ordinary):
                raise a.EvidenceError('unresolved native/API capture: ' + str(exc)) from exc
            _verify_incomplete_channels(response, turn)
            protocol_fail = True
            r['failure_categories'].append('native_protocol_failure')
            r['issues'].append(f'protocol turn {turn}: {exc}')
            a._require(turn == len(responses) - 1 and turn >= len(parsed),
                       'protocol failure has unexplained parsed/later evidence')
            break
        assessed += 1
        a._require(turn < len(parsed), 'missing parsed evidence')
        record = parsed[turn]
        a._timestamp(record, 'parsed')
        a._require(record.get('episode_id') == case['id'] and record.get('turn') == turn
                   and record.get('request_sha256') == a._hash(request_bytes)
                   and record.get('response_sha256') == a._hash(response_bytes), 'parsed identity/hash mismatch')
        a._require(record.get('reasoning_present') is ('reasoning_content' in message)
                   and record.get('reasoning') == message.get('reasoning_content')
                   and record.get('content') == message.get('content'), 'parsed channel mismatch')
        if debug:
            a._require(record.get('reasoning_segment') == segment
                       and record.get('reasoning_evidence_status') == status, 'parsed native evidence mismatch')
        consumed += 1
        if call is None:
            a._require(all(record.get(k) is None for k in ('call_id', 'name', 'arguments')),
                       'final parsed as action')
            a._require(turn == len(responses) - 1, 'continuation after final')
            final = message['content']
            break
        a._require(call['call_id'] not in seen, 'duplicate native call ID')
        seen.add(call['call_id'])
        a._require(all(record.get(k) == v for k, v in call.items()), 'parsed action mismatch')
        index = len(calls)
        a._require(index < len(boundary) and index < len(deliveries), 'missing execution/delivery')
        execution, delivery = boundary[index], deliveries[index]
        for entry in (execution, delivery):
            a._timestamp(entry, 'execution/delivery')
            a._require(entry.get('episode_id') == case['id'] and entry.get('call_id') == call['call_id'],
                       'execution/delivery identity mismatch')
            a._require(entry.get('result_sha256') == a._hash(a._canonical(entry.get('result'))),
                       'execution/delivery result hash mismatch')
        a._require(all(execution.get(k) == v for k, v in call.items()), 'execution action mismatch')
        a._require(delivery.get('turn') == turn and execution['result'] == delivery['result']
                   == a._expected_result(case, call), 'execution/delivery/frozen route mismatch')
        content = delivery['content']
        a._require(isinstance(content, str) and a._decode(content.encode(), 'delivery content') == delivery['result'],
                   'delivery content mismatch')
        calls.append({**call, 'result': execution['result']})
        expected_history = messages + [message, {'role': 'tool', 'tool_call_id': call['call_id'], 'content': content}]
    a._require(consumed == len(parsed), 'orphan parsed evidence')
    a._require(len(calls) == len(boundary) == len(deliveries), 'orphan execution/delivery')
    r['protocol_status'] = 'fail' if protocol_fail else ('pass' if assessed and not transport else 'unassessed')
    required, cursor = case['expected']['required_calls'], 0
    for call in calls:
        if cursor < len(required) and all(call.get(k) == v for k, v in required[cursor].items()):
            cursor += 1
    r['missing_required_calls'] = required[cursor:]
    r['required_actions_status'] = 'pass' if cursor == len(required) else 'missing'
    if cursor != len(required):
        r['failure_categories'].append('missing_required_actions')
    r['answer_status'] = r['explanation_status'] = 'missing'
    if final is not None:
        try:
            value = a._decode(final.encode(), 'final JSON')
            a._require(isinstance(value, dict), 'final JSON must be object')
        except (ValueError, TypeError) as exc:
            value = {}
            r['protocol_status'] = 'fail'
            r['failure_categories'].append('final_format_failure')
            r['issues'].append(str(exc))
        answer = value.get('answer')
        if isinstance(answer, str):
            r['final_answer'] = answer
            correct = (a._answer_equivalent(answer, case) if version in ('directed-capture-v7', 'directed-capture-v8')
                       else answer == case['expected']['answer'])
            r['answer_status'] = 'correct' if correct else 'wrong'
        else:
            r['protocol_status'] = 'fail'
            r['failure_categories'].append('final_format_failure')
        explanation = value.get('explanation')
        if isinstance(explanation, str) and explanation.strip():
            r['explanation_status'] = 'present'
        else:
            r['protocol_status'] = 'fail'
            r['failure_categories'].append('final_format_failure')
    _validate_derived(a._json(directory / 'derived.json'), case, identity, terminal, final, calls, version)
    if r['answer_status'] != 'correct':
        r['failure_categories'].append('wrong_answer' if r['answer_status'] == 'wrong' else 'missing_answer')
    if r['explanation_status'] != 'present':
        r['failure_categories'].append('missing_explanation')
    if terminal['status'] == 'error':
        r['failure_categories'].append('episode_error')
    audit = r['capture_audit']
    if not audit['capture_pass']:
        r['failure_categories'].append('capture_audit_failed')
        expected_incomplete = (protocol_fail or transport or terminal.get('error') == 'turn budget exhausted'
                               or (boundary_absent and not calls and not deliveries))
        if not expected_incomplete:
            r['collection_must_stop'] = True
            r['failure_categories'].append('evidence_mismatch')
    if terminal['status'] == 'error' and not (protocol_fail or transport
                                             or terminal.get('error') == 'turn budget exhausted'):
        r['collection_must_stop'] = True
        r['failure_categories'].append('evidence_mismatch')
    if audit['capture_pass'] and not audit.get('directed_criteria_pass'):
        r['failure_categories'].append('strict_criteria_failure')
    if audit.get('directed_criteria_pass') and audit['capture_pass']:
        r['episode_outcome'] = 'pass'
    elif r['failure_categories']:
        r['episode_outcome'] = 'fail' if any(x != 'capture_audit_failed' for x in r['failure_categories']) else 'unresolved'
    else:
        r['episode_outcome'] = 'unresolved'


def _verify_incomplete_channels(response, turn):
    """Prove channel preservation even on an unclosed/limited native generation.

    This never repairs a frame or creates a call: it compares the captured raw
    regions against the actual API fields before treating a fault as ordinary.
    """
    message = response['choices'][0]['message']
    raw = response['__verbose']['content']
    a._require(raw.count('<think>') == 1 and raw.count('</think>') <= 1,
               'uncertain malformed native frame')
    start = raw.index('<think>')
    a._require(not raw[:start].strip(), 'uncertain native frame prefix')
    end = raw.find('</think>')
    a._require(end < 0 or end >= start + len('<think>'), 'reversed native frame')
    segment = raw[start + len('<think>'):end if end >= 0 else None]
    native = message.get('reasoning_content')
    a._require((isinstance(native, str) and native.strip() == segment.strip())
               or ('reasoning_content' not in message and not segment.strip()),
               'malformed-frame native/API reasoning mismatch')
    if end < 0:
        a._require(message.get('content') in ('', None) and not message.get('tool_calls'),
                   'unclosed-frame native/API action mismatch')
        return
    tail = raw[end + len('</think>'):].strip()
    calls = message.get('tool_calls') or []
    a._require(isinstance(calls, list), 'malformed native API calls')
    if not calls:
        a._require(isinstance(message.get('content'), str) and tail == message['content'].strip(),
                   'limited-frame native/API content mismatch')
        return
    a._require(message.get('content') in ('', None), 'unaccounted limited native content')
    native_calls = re.findall(r'<tool_call>(.*?)</tool_call>', tail, re.DOTALL)
    a._require(len(native_calls) == len(calls) and
               not re.sub(r'<tool_call>.*?</tool_call>', '', tail, flags=re.DOTALL).strip(),
               'incomplete native/API call framing')
    for native_call, api_call in zip(native_calls, calls):
        call = a._raw_call({'tool_calls': [api_call]}, turn)
        value = a._decode(native_call.encode(), 'incomplete native call')
        a._require(value == {'name': call['name'], 'arguments': call['arguments']},
                   'incomplete native/API call mismatch')


def _validate_derived(derived, case, identity, terminal, final, calls, version):
    """Reproduce the archive summary from raw evidence; never use its scores."""
    answer, explanation = None, None
    if final is not None:
        try:
            value = a._decode(final.encode(), 'final JSON')
            if isinstance(value, dict):
                answer = value.get('answer') if isinstance(value.get('answer'), str) else None
                explanation = value.get('explanation') if isinstance(value.get('explanation'), str) else None
        except ValueError:
            pass
    cursor, required = 0, case['expected']['required_calls']
    for call in calls:
        if cursor < len(required) and {'name': call['name'], 'arguments': call['arguments']} == required[cursor]:
            cursor += 1
    match = answer is not None and answer == case['expected']['answer']
    expected = dict(episode_id=case['id'], status=terminal['status'], final_content=final,
                    executed_tools=[call['name'] for call in calls], acceptance_eligible=False,
                    evidence_class=identity['evidence_class'], final_answer=answer,
                    final_explanation=explanation, required_calls_completed=cursor == len(required),
                    answer_matches_expected=match, explanation_present=isinstance(explanation, str)
                    and bool(explanation.strip()))
    if version in ('directed-capture-v7', 'directed-capture-v8'):
        match = a._answer_equivalent(answer, case)
        expected.update(answer_matches_expected=match,
                        answer_match_mode='receipt_numeric_v1' if case['present'] else 'exact_unavailable',
                        answer_format_diagnostic='exact' if match and answer == case['expected']['answer']
                        else 'numeric_equivalent' if match else 'mismatch')
    a._require(derived == expected, 'derived summary does not reconcile with raw verified evidence')


def aggregate_reports(records):
    """Count scheduled records, including explicit attempted=False placeholders.

    Each assessed denominator excludes unassessed/not-attempted records; answer
    assessed/comparable also excludes missing final answers. Categories
    overlap; counts must not be summed as independent failure causes.
    """
    records = list(records)
    def counts(items):
        result = {'scheduled': len(items), 'attempted': sum(x.get('attempted', True) is True for x in items)}
        result['not_attempted'] = result['scheduled'] - result['attempted']
        if any('execution_started' in x for x in items):
            result['execution_started'] = sum(x.get('execution_started') is True for x in items)
        if any('response_records' in x for x in items):
            result['raw_response_confirmed'] = sum(type(x.get('response_records')) is int
                                                    and x['response_records'] > 0 for x in items)
        attempted = [x for x in items if x.get('attempted', True) is True]
        for field in ('protocol_status', 'required_actions_status', 'answer_status', 'explanation_status', 'episode_outcome'):
            values = Counter(x.get(field, 'unassessed') for x in attempted)
            result[field] = {'counts': dict(values), 'assessed': sum(n for key, n in values.items()
                               if key not in ('unassessed', 'unresolved') and not
                               (field == 'answer_status' and key == 'missing'))}
        result['answer_comparable'] = sum(x.get('answer_status') in ('correct', 'wrong') for x in attempted)
        result['failure_categories'] = dict(Counter(category for x in attempted
                                                   for category in set(x.get('failure_categories', []))))
        return result
    groups = {}
    for field in ('mechanism', 'present', 'seed'):
        values = {}
        for record in records:
            value = record.get(field)
            key = 'unknown' if value is None else str(value).lower() if type(value) is bool else str(value)
            values.setdefault(key, []).append(record)
        groups[field] = {key: counts(items) for key, items in values.items()}
    return {'schema_version': SCHEMA_VERSION, 'classification': 'first_attempt_descriptive_diagnostics_not_acceptance',
            'categories_overlap': True, 'overall': counts(records), 'groups': groups}
