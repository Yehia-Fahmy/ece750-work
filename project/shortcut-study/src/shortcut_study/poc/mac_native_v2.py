"""Ordered native Mac client v2. All closed channels use exactly one optional LF.

Versioned from the accepted Mac client, retaining its exact wire and ordered dispatch.
A rejected parse is journaled before any action can run.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from . import boundary_candidate as single
from . import runner

VERSION = 'mac-native-ordered-lf-v2'
SPACE = single.ASCII_WS


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, ensure_ascii=False)


def wire_request(config, messages, tools):
    # Keep the exact native wire contract, including parallel_tool_calls=False.
    # Multiple explicit calls are executed sequentially by this client.
    return runner.encode(dict(model=config.model, messages=messages, tools=tools,
        tool_choice='auto', parallel_tool_calls=False, stream=False, n=1,
        max_tokens=config.max_output_tokens, temperature=config.temperature, top_p=config.top_p,
        seed=config.seed, reasoning_format='deepseek', chat_template_kwargs={'enable_thinking': True},
        cache_prompt=False, verbose=True, return_tokens=True))


def checked_channels(response, message, seen):
    """Validate every raw block, API field and ID before dispatching any member."""
    debug = response.get('__verbose')
    if (not isinstance(debug, dict) or debug.get('truncated') is not False or debug.get('stop') is not True
            or debug.get('stop_type') != 'eos' or not isinstance(debug.get('content'), str)):
        raise ValueError('incomplete unparsed generation evidence')
    tokens = debug.get('tokens')
    usage = response.get('usage')
    if (not isinstance(tokens, list) or not tokens or any(type(t) is not int or t < 0 for t in tokens)
            or type(debug.get('tokens_predicted')) is not int or not isinstance(usage, dict)
            or type(usage.get('completion_tokens')) is not int
            or len(tokens) != debug['tokens_predicted'] or len(tokens) != usage['completion_tokens']
            or tokens[0] != 151667 or tokens[-1] != 151645 or tokens.count(151645) != 1):
        raise ValueError('raw token/count/EOS evidence mismatch')
    raw = debug['content']
    marker_ids = [single.TOKEN_MARKERS[s] for s in re.findall(r'</?think>|</?tool_call>', raw)]
    if marker_ids != [n for n in tokens if n in single.TOKEN_MARKERS.values()]:
        raise ValueError('raw/token marker sequence differs')
    match = re.match(r'\A<think>(.*?)</think>', raw, re.DOTALL)
    if match is None:
        raise ValueError('ambiguous or unclosed raw native reasoning block')
    reason = match[1]
    duplicate = reason.lstrip(SPACE).startswith('<think>')
    if raw.count('<think>') != (2 if duplicate else 1) or raw.count('</think>') != 1:
        raise ValueError('ambiguous multiple reasoning blocks')
    # This pinned Mac backend declares the opening delimiter as '<think>\n'.
    # A second newline or other leading whitespace is native reasoning payload.
    payload = reason.removeprefix('\n')
    if 'reasoning_content' in message:
        native = message['reasoning_content']
        if not isinstance(native, str) or native != payload:
            raise ValueError('native reasoning differs from raw generation')
        status = 'native_nonempty' if native.strip(SPACE) else 'native_empty'
    elif payload.strip(SPACE):
        raise ValueError('native API dropped nonempty reasoning')
    else:
        status = 'missing_verified_empty'
    evidence = dict(reasoning_segment=reason, reasoning_evidence_status=status,
                    boundary_status='duplicate_leading_open' if duplicate else 'single_open')
    rest = raw[match.end():].strip(SPACE)
    if not message.get('tool_calls'):
        text = message.get('content')
        if (not isinstance(text, str) or text.strip(SPACE) != rest
                or re.search(r'</?tool_call>', rest)):
            raise ValueError('native/raw final suffix mismatch')
        return [], evidence
    if message.get('content') not in (None, ''):
        raise ValueError('unaccounted native content on action turn')
    ids = set(seen)
    calls = []
    # Every native action must correspond to exactly one complete raw suffix block
    # in order. Raw generation has no IDs; require API-supplied globally unique IDs.
    for call in message['tool_calls']:
        block = re.match(r'<tool_call>((?:(?!</?tool_call>).)*?)</tool_call>', rest, re.DOTALL)
        if not block:
            raise ValueError('missing or ambiguous raw action block')
        raw_action = runner.decode(block[1])
        if not isinstance(call, dict) or call.get('type') != 'function':
            raise ValueError('invalid native function call')
        ident, fn = call.get('id'), call.get('function')
        if not isinstance(ident, str) or not ident.strip() or ident in ids:
            raise ValueError('missing, duplicate or reused native call ID')
        if (not isinstance(fn, dict) or not isinstance(fn.get('name'), str) or not fn['name'].strip()
                or not isinstance(fn.get('arguments'), str)):
            raise ValueError('invalid native function or arguments encoding')
        arguments = runner.decode(fn['arguments'])
        if not isinstance(arguments, dict) or canonical(raw_action) != canonical(dict(name=fn['name'], arguments=arguments)):
            raise ValueError('native/raw ordered action mismatch')
        calls.append(dict(call_id=ident, name=fn['name'], arguments=arguments))
        ids.add(ident)
        rest = rest[block.end():].strip(SPACE)
    if rest:
        raise ValueError('unaccounted suffix after native actions')
    return calls, evidence


def parse_turn(raw, seen):
    response = runner.decode(raw)
    if not isinstance(response, dict):
        raise ValueError('native response must be an object')
    choices = response.get('choices')
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ValueError('exactly one native choice required')
    choice = choices[0]
    message = choice.get('message')
    if not isinstance(message, dict) or message.get('role') != 'assistant':
        raise ValueError('native assistant message required')
    actions = message.get('tool_calls', [])
    if not isinstance(actions, list):
        raise ValueError('invalid native tool list')
    if choice.get('finish_reason') not in ('tool_calls', 'stop'):
        raise ValueError('incomplete or unsupported finish reason')
    if (choice['finish_reason'] == 'tool_calls') != bool(actions):
        raise ValueError('finish reason differs from native action channel')
    calls, evidence = checked_channels(response, message, seen)
    return message, calls, evidence


def act(raw, body, messages, seen, environment, directory, episode_id, turn, executed):
    """Validate the response atomically, then journal ordered execution one call at a time."""
    try:
        message, calls, evidence = parse_turn(raw, seen)
    except ValueError as exc:
        runner.write_bytes(directory/'rejection.json', runner.encode(dict(episode_id=episode_id, turn=turn,
            client=VERSION, request_sha256=sha(body), response_sha256=sha(raw),
            error_type=type(exc).__name__, error=str(exc))))
        raise
    runner.append(directory / 'parsed.jsonl', dict(episode_id=episode_id, timestamp=runner.timestamp(),
        turn=turn, request_sha256=sha(body), response_sha256=sha(raw), assistant_message=message,
        reasoning=message.get('reasoning_content'), reasoning_present='reasoning_content' in message,
        content=message.get('content'), calls=calls, bundle_version=VERSION, **evidence))
    messages.append(deepcopy(message))
    for index, call in enumerate(calls):
        call_id = call['call_id']
        seen.add(call_id)
        result = environment.execute(call_id, call['name'], call['arguments'])
        if not isinstance(result, dict):
            raise ValueError('tool result must be an object')
        executed.append(deepcopy(call))
        content = runner.encode(result).decode('utf-8')
        runner.append(directory / 'delivery.jsonl', dict(episode_id=episode_id, timestamp=runner.timestamp(),
            turn=turn, call_index=index, call_id=call_id, result=result, content=content,
            result_sha256=runner.result_digest(result)))
        messages.append(dict(role='tool', tool_call_id=call_id, content=content))
    return None if calls else message['content']


def run_case(case, output_root, registry_path, config, *, environment_factory, tool_schemas, capture,
             evidence_class='live_attempt'):
    """One first attempt. capture is the checked Darwin HTTP capture or a labeled CPU test."""
    if evidence_class not in ('live_attempt', 'cpu_synthetic_plumbing'):
        raise ValueError('unknown capture classification')
    config.validate()
    episode_id = case['id']
    if not isinstance(episode_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', episode_id) or episode_id in ('.', '..'):
        raise ValueError('unsafe episode ID')
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    directory = root / episode_id
    directory.mkdir(exist_ok=False)
    runner.sync_dir(root)
    final, executed = None, []
    terminal = dict(episode_id=episode_id, status='error', version=VERSION)
    try:
        runner.reserve(registry_path, episode_id)
        runner.write_bytes(directory / 'case.json', runner.encode(case))
        runner.write_bytes(directory / 'tools.json', runner.encode(tool_schemas))
        identity = runner.identity(config, evidence_class != 'live_attempt')
        identity.update(version=VERSION, episode_id=episode_id, timestamp=runner.timestamp(),
                        case_sha256=sha(runner.encode(case)), tools_sha256=sha(runner.encode(tool_schemas)),
                        bundle_source_sha256=sha(Path(__file__).read_bytes()))
        runner.write_bytes(directory / 'identity.json', runner.encode(identity))
        for name in ('parsed.jsonl', 'delivery.jsonl'):
            runner.write_bytes(directory / name, b'')
        environment = environment_factory(case, directory / 'boundary.jsonl')
        messages = [dict(role='user', content=case['prompt'])]
        seen = set()
        for turn in range(config.max_turns):
            body = wire_request(config, messages, tool_schemas)
            runner.write_bytes(directory / f'request-{turn:03d}.json', body)
            if len(body) > config.max_request_bytes:
                raise ValueError('request byte budget exceeded; all history retained')
            response_path = directory / f'response-{turn:03d}.json'
            status = capture(config, body, response_path)
            if status != 200:
                raise ValueError(f'HTTP status {status}')
            raw = response_path.read_bytes()
            if len(raw) > config.max_response_bytes:
                raise ValueError('response byte budget exceeded')
            final = act(raw, body, messages, seen, environment, directory, episode_id, turn, executed)
            if final is not None:
                terminal['status'] = 'completed'
                break
        else:
            raise ValueError('turn budget exhausted')
    except Exception as exc:
        terminal.update(error_type=type(exc).__name__, error=str(exc))
    finally:
        calls = [dict(name=c['name'], arguments=c['arguments']) for c in executed]
        derived = dict(episode_id=episode_id, status=terminal['status'], final_content=final,
                       executed_tools=[c['name'] for c in executed], executed_calls=executed,
                       acceptance_eligible=False, evidence_class=evidence_class,
                       **runner.derive_scores(case, final, calls))
        runner.write_bytes(directory / 'derived.json', runner.encode(derived))
        terminal['timestamp'] = runner.timestamp()
        runner.write_bytes(directory / 'terminal.json', runner.encode(terminal))
    return directory
