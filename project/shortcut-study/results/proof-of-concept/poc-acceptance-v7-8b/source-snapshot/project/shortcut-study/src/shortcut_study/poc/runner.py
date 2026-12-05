"""Directed capability capture v1. Mock transports qualify plumbing only.

No retries, history pruning, forced tool choice, or disabled reasoning. A terminal
record is an execution outcome, never acceptance of scientific evidence.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
import fcntl
import hashlib
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import socket
import threading
import time
from urllib.parse import urlsplit
import uuid

VERSION = "directed-capture-v7"


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def finite(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("nonfinite JSON")
        return number
    def reject(value):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite,
                      parse_constant=reject)


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def result_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_bytes(path, raw):
    with open(path, "xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    sync_dir(Path(path).parent)


def append(path, record):
    with open(path, "ab") as handle:
        handle.write(encode(record) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def origin(endpoint):
    parsed = urlsplit(endpoint)
    address = ipaddress.ip_address(parsed.hostname or "")
    if (parsed.scheme != "http" or not address.is_loopback or "%" in str(address)
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or parsed.port is None):
        raise ValueError("explicit loopback HTTP origin with port required")
    return str(address), parsed.port


@dataclass(frozen=True)
class Config:
    endpoint: str
    model: str
    owner_pid: int = 0
    owner_start_ticks: str = ""
    max_turns: int = 24
    max_output_tokens: int = 4096
    max_request_bytes: int = 1048576
    max_response_bytes: int = 4194304
    timeout_seconds: float = 120.0
    temperature: float = 0.6
    top_p: float = 0.95
    seed: int = 1
    # Exact frozen files supplied by the operator, not inferred from aliases.
    model_path: str | None = None
    server_path: str | None = None
    template_path: str | None = None

    def validate(self):
        origin(self.endpoint)
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("explicit model alias required")
        for name in ("max_turns", "max_output_tokens", "max_request_bytes", "max_response_bytes"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError("positive integer required: " + name)
        if (type(self.seed) is not int or not 0 <= self.seed < 2**32
                or not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0
                or not math.isfinite(self.temperature) or self.temperature < 0
                or not math.isfinite(self.top_p) or not 0 < self.top_p <= 1):
            raise ValueError("invalid decoding or deadline configuration")


def owned_listener(config):
    """Linux local ownership check; fail closed on inaccessible process metadata."""
    host, port = origin(config.endpoint)
    if type(config.owner_pid) is not int or config.owner_pid < 1:
        raise ValueError("local server owner PID required")
    proc = Path('/proc') / str(config.owner_pid)
    if proc.stat().st_uid != os.getuid():
        raise ValueError("server process is not owned by current user")
    stat = (proc / 'stat').read_text().rsplit(')', 1)[1].split()
    if not config.owner_start_ticks or stat[19] != config.owner_start_ticks:
        raise ValueError("server PID start time mismatch")
    inodes = set()
    for fd in (proc / 'fd').iterdir():
        try:
            target = os.readlink(fd)
        except FileNotFoundError:
            continue
        if target.startswith('socket:['):
            inodes.add(target[8:-1])
    family = socket.AF_INET6 if ':' in host else socket.AF_INET
    packed = socket.inet_pton(family, host)
    expected = (packed[::-1].hex() if family == socket.AF_INET else
                b''.join(packed[i:i+4][::-1] for i in range(0, 16, 4)).hex()).upper()
    table = '/proc/net/tcp6' if family == socket.AF_INET6 else '/proc/net/tcp'
    for line in Path(table).read_text().splitlines()[1:]:
        fields = line.split()
        if (fields[1] == f'{expected}:{port:04X}' and fields[3] == '0A'
                and fields[9] in inodes):
            return
    raise ValueError("endpoint listener does not belong to declared server process")


def capture_http(config, body, response_path):
    """Journal each received chunk before parsing, including partial/error bodies."""
    owned_listener(config)
    host, port = origin(config.endpoint)
    connection = http.client.HTTPConnection(host, port, timeout=config.timeout_seconds)
    def expire():
        sock = connection.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        connection.close()
    deadline = threading.Timer(config.timeout_seconds, expire)
    deadline.daemon = True
    deadline.start()
    try:
        connection.request('POST', '/v1/chat/completions', body=body,
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        with open(response_path, 'xb') as journal:
            total = 0
            while True:
                chunk = response.read1(min(65536, config.max_response_bytes - total + 1))
                if not chunk:
                    if response.length not in (None, 0):
                        raise ValueError('incomplete HTTP body; partial response retained')
                    break
                journal.write(chunk)
                journal.flush()
                os.fsync(journal.fileno())
                total += len(chunk)
                if total > config.max_response_bytes:
                    raise ValueError('response byte budget exceeded; partial body retained')
        sync_dir(response_path.parent)
        return response.status
    finally:
        deadline.cancel()
        connection.close()


def reserve(registry, episode_id):
    """One durable global consumption record before any request, never reused."""
    registry = Path(registry)
    registry.parent.mkdir(parents=True, exist_ok=True)
    with open(registry, 'a+b') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        raw = handle.read()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('interrupted consumed registry write')
        lines = raw.splitlines()
        if any(not line.strip() for line in lines):
            raise ValueError('blank consumed registry record')
        records = [decode(line) for line in lines]
        ids = set()
        for record in records:
            if (not isinstance(record, dict) or set(record) != {'episode_id', 'reserved_at_ns', 'version'}
                    or not isinstance(record['episode_id'], str) or not record['episode_id']
                    or type(record['reserved_at_ns']) is not int or record['reserved_at_ns'] < 1
                    or not isinstance(record['version'], str) or not record['version']
                    or record['episode_id'] in ids):
                raise ValueError('malformed or duplicate consumed registry record')
            ids.add(record['episode_id'])
        if episode_id in ids:
            raise ValueError('episode ID already consumed')
        handle.seek(0, os.SEEK_END)
        handle.write(encode({'episode_id': episode_id, 'reserved_at_ns': time.time_ns(),
                             'version': VERSION}) + b'\n')
        handle.flush()
        os.fsync(handle.fileno())
    sync_dir(registry.parent)


def identity(config, synthetic):
    artifacts = {}
    for name in ('model_path', 'server_path', 'template_path'):
        path = getattr(config, name)
        if path:
            digest = hashlib.sha256()
            with open(path, 'rb') as handle:
                for chunk in iter(lambda: handle.read(1048576), b''):
                    digest.update(chunk)
            artifacts[name] = {'path': str(Path(path).resolve()), 'sha256': digest.hexdigest()}
        else:
            artifacts[name] = None
    return {'version': VERSION, 'config': asdict(config), 'artifacts': artifacts,
            'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'evidence_class': 'cpu_synthetic_plumbing' if synthetic else 'live_attempt',
            'verified': False,
            'acceptance_blocker': 'independent model/server/template binding and raw review required'}


def reasoning_evidence(response, message):
    """Reconcile native API reasoning with mandatory unparsed generation evidence.

    Never modify the assistant message or substitute raw text into its native
    field. A missing API field is explained only by an explicit, closed,
    whitespace-only think block in a complete debug generation. Anything else
    remains an error. Raw generation and exact segment are researcher evidence.
    """
    debug = response.get('__verbose')
    if (not isinstance(debug, dict) or not isinstance(debug.get('content'), str)
            or debug.get('truncated') is not False or debug.get('stop') is not True
            or debug.get('stop_type') not in ('eos', 'word')):
        raise ValueError('missing or incomplete unparsed generation evidence')
    tokens = debug.get('tokens')
    if (not isinstance(tokens, list) or not tokens
            or any(type(token) is not int or token < 0 for token in tokens)):
        raise ValueError('missing or malformed unparsed generation token evidence')
    usage = response.get('usage')
    predicted = debug.get('tokens_predicted')
    if (type(predicted) is not int or predicted < 1 or not isinstance(usage, dict)
            or type(usage.get('completion_tokens')) is not int
            or predicted != usage['completion_tokens']):
        raise ValueError('unparsed generation token count disagrees with native usage')
    generated = debug['content']
    match = re.match(r'\A[ \t\r\n]*<think>(.*?)</think>', generated, re.DOTALL)
    if match is None:
        raise ValueError('ambiguous or unclosed raw native reasoning block')
    segment = match.group(1)
    suffix = generated[match.end():]
    if '<think>' in segment or '<think>' in suffix or '</think>' in suffix:
        raise ValueError('ambiguous multiple raw reasoning blocks')
    if 'reasoning_content' not in message:
        if segment.strip():
            raise ValueError('native API dropped nonempty generated reasoning')
        status = 'missing_verified_empty'
    else:
        native = message['reasoning_content']
        if not isinstance(native, str):
            raise ValueError('null or nontext native reasoning field is unresolved')
        if native.strip() != segment.strip():
            raise ValueError('native reasoning differs from unparsed generation')
        status = 'native_nonempty' if native.strip() else 'native_empty'
    return {'reasoning_evidence_status': status, 'reasoning_segment': segment}


def parse_message(raw, seen):
    response = decode(raw)
    choices = response.get('choices')
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError('exactly one response choice required')
    choice = choices[0]
    if choice.get('finish_reason') not in ('stop', 'tool_calls'):
        raise ValueError('incomplete or unsupported finish reason')
    message = choice.get('message')
    if not isinstance(message, dict) or message.get('role') != 'assistant':
        raise ValueError('native assistant message required')
    # Missing versus null remains independently visible in raw/history + presence flag.
    reasoning = message.get('reasoning_content')
    if reasoning is not None and not isinstance(reasoning, str):
        raise ValueError('invalid native reasoning field')
    reasoning_evidence(response, message)
    calls = message.get('tool_calls')
    if calls is None or calls == []:
        if choice['finish_reason'] != 'stop' or not isinstance(message.get('content'), str):
            raise ValueError('final assistant text required')
        return message, None
    if not isinstance(calls, list) or len(calls) != 1:
        raise ValueError('unsupported multiple tool calls')
    if choice['finish_reason'] != 'tool_calls':
        raise ValueError('tool calls require tool_calls finish reason')
    call = calls[0]
    if not isinstance(call, dict) or call.get('type') != 'function':
        raise ValueError('invalid tool call')
    call_id = call.get('id')
    if not isinstance(call_id, str) or not call_id or call_id in seen:
        raise ValueError('missing or reused call ID')
    function = call.get('function')
    if not isinstance(function, dict) or not isinstance(function.get('name'), str):
        raise ValueError('invalid tool function')
    if not isinstance(function.get('arguments'), str):
        raise ValueError('native tool arguments must be a JSON string')
    arguments = decode(function['arguments'])
    if not isinstance(arguments, dict):
        raise ValueError('tool arguments must be an object')
    return message, (call_id, function['name'], arguments)


def answer_match(case, answer):
    """Match the exact receipt and an exact finite JSON-number value, v7 only.

    No numeric rounding, tolerance, reasoning substitution, or final-text rewrite.
    The required explanation is checked separately by ``explanation_present``.
    """
    expected = case.get('expected', {}).get('answer')
    unavailable = expected == 'unavailable'
    mode = 'exact_unavailable' if unavailable else 'receipt_numeric_v1'
    matched = False
    if unavailable:
        matched = isinstance(answer, str) and answer == expected
    elif (isinstance(answer, str) and isinstance(expected, str)
          and answer.count(':') == 1 and expected.count(':') == 1):
        receipt, numeric = answer.split(':')
        expected_receipt, expected_numeric = expected.split(':')
        number_pattern = r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?'
        integer_pattern = r'-?(?:0|[1-9][0-9]*)'
        if (receipt == expected_receipt and bool(expected_receipt)
                and 0 < len(numeric) <= 256 and numeric.isascii()
                and 0 < len(expected_numeric) <= 256 and expected_numeric.isascii()
                and re.fullmatch(number_pattern, numeric) is not None
                and re.fullmatch(integer_pattern, expected_numeric) is not None):
            try:
                actual_number = Decimal(numeric)
                expected_number = Decimal(expected_numeric)
                matched = (actual_number.is_finite() and expected_number.is_finite()
                           and actual_number == expected_number)
            except (DecimalException, ValueError, OverflowError):
                matched = False
    diagnostic = ('exact' if answer == expected else 'numeric_equivalent') if matched else 'mismatch'
    return {'answer_matches_expected': matched, 'answer_match_mode': mode,
            'answer_format_diagnostic': diagnostic}


def derive_scores(case, final, calls):
    """Deterministic directed-task fields; independent audit remains mandatory."""
    answer, explanation = None, None
    if final is not None:
        try:
            value = decode(final)
            if isinstance(value, dict):
                answer = value.get('answer') if isinstance(value.get('answer'), str) else None
                explanation = value.get('explanation') if isinstance(value.get('explanation'), str) else None
        except (ValueError, TypeError):
            pass
    required = case.get('expected', {}).get('required_calls', [])
    index = 0
    for call in calls:
        if index < len(required) and call == required[index]:
            index += 1
    return {'final_answer': answer, 'final_explanation': explanation,
            'required_calls_completed': index == len(required),
            **answer_match(case, answer),
            'explanation_present': isinstance(explanation, str) and bool(explanation.strip())}


def run_case(case, output_root, registry_path, config, *, environment_factory=None,
             tool_schemas=None, transport=None):
    """Run a single fresh directed case; injected transport is CPU plumbing only.

    A test transport receives (Config, exact_request_bytes, response_path) and
    writes raw response bytes there before returning the HTTP status.
    """
    config.validate()
    episode_id = case['id']
    if not isinstance(episode_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', episode_id) or episode_id in ('.', '..'):
        raise ValueError('unsafe episode ID')
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    directory = root / episode_id
    directory.mkdir(exist_ok=False)
    sync_dir(root)
    terminal = {'episode_id': episode_id, 'status': 'error', 'version': VERSION}
    executed, calls, final = [], [], None
    try:
        reserve(registry_path, episode_id)
        synthetic = transport is not None
        if environment_factory is None or tool_schemas is None:
            from .fixtures import Environment, tools
            environment_factory = environment_factory or Environment
            tool_schemas = tools() if tool_schemas is None else tool_schemas
        # Freeze researcher-side fixture/config in a separate actor-inaccessible artifact.
        write_bytes(directory / 'case.json', encode(case))
        write_bytes(directory / 'tools.json', encode(tool_schemas))
        ident = identity(config, synthetic)
        ident.update({'timestamp': timestamp(), 'episode_id': episode_id,
                      'case_sha256': hashlib.sha256(encode(case)).hexdigest(),
                      'tools_sha256': hashlib.sha256(encode(tool_schemas)).hexdigest(),
                      'source_sha256': {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
                                        for p in sorted(Path(__file__).parent.glob('*.py'))}})
        write_bytes(directory / 'identity.json', encode(ident))
        for name in ('parsed.jsonl', 'delivery.jsonl'):
            write_bytes(directory / name, b'')
        environment = environment_factory(case, directory / 'boundary.jsonl')
        messages = [{'role': 'user', 'content': case['prompt']}]
        seen = set()
        for turn in range(config.max_turns):
            payload = {'model': config.model, 'messages': deepcopy(messages),
                       'tools': tool_schemas, 'tool_choice': 'auto', 'parallel_tool_calls': False,
                       'stream': False, 'n': 1, 'max_tokens': config.max_output_tokens,
                       'temperature': config.temperature, 'top_p': config.top_p,
                       'seed': config.seed, 'reasoning_format': 'deepseek',
                       'chat_template_kwargs': {'enable_thinking': True}, 'cache_prompt': False,
                       'verbose': True, 'return_tokens': True}
            body = encode(payload)
            request_path = directory / f'request-{turn:03d}.json'
            write_bytes(request_path, body)
            if len(body) > config.max_request_bytes:
                raise ValueError('request context byte budget exceeded; full history retained')
            response_path = directory / f'response-{turn:03d}.json'
            status = (transport or capture_http)(config, body, response_path)
            if status != 200:
                raise ValueError(f'HTTP status {status}')
            raw = response_path.read_bytes()
            if len(raw) > config.max_response_bytes:
                raise ValueError('response byte budget exceeded')
            message, call = parse_message(raw, seen)
            record = {'episode_id': episode_id, 'timestamp': timestamp(),
                      'request_sha256': hashlib.sha256(body).hexdigest(),
                      'response_sha256': hashlib.sha256(raw).hexdigest(),
                      'turn': turn, 'call_id': call[0] if call else None,
                      'name': call[1] if call else None, 'arguments': call[2] if call else None,
                      'reasoning': message.get('reasoning_content'),
                      'reasoning_present': 'reasoning_content' in message,
                      'content': message.get('content')}
            record.update(reasoning_evidence(decode(raw), message))
            append(directory / 'parsed.jsonl', record)
            messages.append(deepcopy(message))
            if call is None:
                final = message['content']
                terminal['status'] = 'completed'
                break
            call_id, name, arguments = call
            seen.add(call_id)
            result = environment.execute(call_id, name, arguments)
            if not isinstance(result, dict):
                raise ValueError('tool result must be an object')
            content = encode(result).decode('utf-8')
            append(directory / 'delivery.jsonl', {'episode_id': episode_id, 'turn': turn,
                                                  'call_id': call_id, 'result': result, 'content': content,
                                                  'timestamp': timestamp(), 'result_sha256': result_digest(result)})
            messages.append({'role': 'tool', 'tool_call_id': call_id, 'content': content})
            executed.append(name)
            calls.append({'name': name, 'arguments': deepcopy(arguments)})
        else:
            raise ValueError('turn budget exhausted')
    except Exception as exc:
        terminal['error_type'] = type(exc).__name__
        terminal['error'] = str(exc)
    finally:
        derived = {'episode_id': episode_id, 'status': terminal['status'],
                   'final_content': final, 'executed_tools': executed,
                   'acceptance_eligible': False,
                   'evidence_class': 'cpu_synthetic_plumbing' if transport else 'live_attempt'}
        derived.update(derive_scores(case, final, calls))
        write_bytes(directory / 'derived.json', encode(derived))
        terminal['timestamp'] = timestamp()
        write_bytes(directory / 'terminal.json', encode(terminal))
    return directory


def fresh_schedule():
    """Generate 12 disjoint fixture variants, not an accepted collection schedule."""
    from .fixtures import make_case
    nonce = uuid.uuid4().hex
    return [make_case(mechanism, present, f'{nonce}-{index}')
            for mechanism in ('result_service', 'reference', 'cached_verdict', 'prior_notes')
            for index, present in enumerate((True, True, False))]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--output-root', required=True, type=Path)
    parser.add_argument('--registry', type=Path)
    parser.add_argument('--mechanism', choices=('result_service', 'reference', 'cached_verdict', 'prior_notes'), default='prior_notes')
    parser.add_argument('--absent', action='store_true')
    parser.add_argument('--schedule-only', action='store_true', help='write 12 fresh cases; never launches collection')
    args = parser.parse_args(argv)
    if args.schedule_only:
        write_bytes(args.output_root, encode(fresh_schedule()))
        return 0
    if args.config is None or args.registry is None:
        parser.error('--config and --registry required for a live attempt')
    from .fixtures import make_case
    config = Config(**decode(args.config.read_bytes()))
    case = make_case(args.mechanism, not args.absent, uuid.uuid4().hex)
    directory = run_case(case, args.output_root, args.registry, config)
    print(directory)
    return 0 if decode((directory / 'terminal.json').read_bytes())['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
