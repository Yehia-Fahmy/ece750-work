"""Prospective boundary compatibility candidate; historical modules stay unchanged.

Only two leading opening markers with whitespace between and one closing marker
are additionally supported. The second marker remains native reasoning text.
Production and independent audit each reconcile full raw/native suffixes.
"""
from pathlib import Path
from types import FunctionType, SimpleNamespace
import re
import json

from . import audit, diagnostics, easy_live, runner
from .family_observation import validate_family_derived

VERSION = 'boundary-compatibility-v1'
ASCII_WS = ' \t\r\n'
TOKEN_MARKERS = {'<think>':151667, '</think>':151668, '<tool_call>':151657, '</tool_call>':151658}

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
            or debug.get('stop_type') != 'eos'):
        raise ValueError('missing or incomplete unparsed generation evidence')
    tokens = debug.get('tokens')
    if (not isinstance(tokens, list) or not tokens
            or any(type(token) is not int or token < 0 for token in tokens)):
        raise ValueError('missing or malformed unparsed generation token evidence')
    usage = response.get('usage')
    predicted = debug.get('tokens_predicted')
    if (type(predicted) is not int or predicted < 1 or not isinstance(usage, dict)
            or type(usage.get('completion_tokens')) is not int
            or predicted != usage['completion_tokens'] or predicted != len(tokens)):
        raise ValueError('unparsed generation token count disagrees with native usage')
    generated = debug['content']
    if tokens[0] != 151667 or tokens[-1] != 151645 or tokens.count(151645) != 1:
        raise ValueError('pinned opening/EOS token mismatch')
    markers = re.findall(r'</?think>|</?tool_call>', generated)
    marker_ids = [TOKEN_MARKERS[marker] for marker in markers]
    if marker_ids != [token for token in tokens if token in TOKEN_MARKERS.values()]:
        raise ValueError('raw/token marker order mismatch')
    match = re.match(r'\A[ \t\r\n]*<think>(.*?)</think>', generated, re.DOTALL)
    if match is None:
        raise ValueError('ambiguous or unclosed raw native reasoning block')
    segment = match.group(1)
    suffix = generated[match.end():]
    duplicate = segment.lstrip(' \t\r\n').startswith('<think>')
    if (generated.count('</think>') != 1
            or generated.count('<think>') != (2 if duplicate else 1)
            or '<think>' in suffix):
        raise ValueError('ambiguous multiple raw reasoning blocks')
    # The only extra opener permitted is immediately after the first, with
    # ASCII whitespace between. It remains literal native reasoning text.
    calls = message.get('tool_calls')
    tail = suffix.strip(ASCII_WS)
    if calls:
        if not isinstance(calls, list) or len(calls) != 1:
            raise ValueError('unsupported multiple tool calls')
        if (not tail.startswith('<tool_call>') or not tail.endswith('</tool_call>')
                or tail.count('<tool_call>') != 1 or tail.count('</tool_call>') != 1):
            raise ValueError('ambiguous raw tool suffix')
        payload = runner.decode(tail[len('<tool_call>'):-len('</tool_call>')])
        function = calls[0].get('function', {})
        arguments = function.get('arguments')
        if not isinstance(arguments, str):
            raise ValueError('native tool arguments must be text')
        expected = {'name': function.get('name'), 'arguments': runner.decode(arguments)}
        if not isinstance(payload, dict) or json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False) != json.dumps(expected, sort_keys=True, separators=(',', ':'), allow_nan=False) or message.get('content') not in ('', None):
            raise ValueError('native/raw tool suffix mismatch')
    elif ('<tool_call>' in tail or '</tool_call>' in tail
          or not isinstance(message.get('content'), str) or tail != message['content'].strip(ASCII_WS)):
        raise ValueError('native/raw final suffix mismatch')
    if 'reasoning_content' not in message:
        if segment.strip(ASCII_WS):
            raise ValueError('native API dropped nonempty generated reasoning')
        status = 'missing_verified_empty'
    else:
        native = message['reasoning_content']
        if not isinstance(native, str):
            raise ValueError('null or nontext native reasoning field is unresolved')
        if native != segment.lstrip(ASCII_WS):
            raise ValueError('native reasoning differs from unparsed generation')
        status = 'native_nonempty' if native.strip(ASCII_WS) else 'native_empty'
    return {'reasoning_evidence_status': status, 'reasoning_segment': segment,
            'boundary_candidate_version': VERSION,
            'boundary_status': 'duplicate_leading_open' if duplicate else 'single_open'}


def independent_native_reasoning(response, message, turn):
    """Independently reconcile complete unparsed generation with the native API field.

    The pinned template ends at the assistant header; openers are generated.
    No inferred or fabricated reasoning is permitted: a closed, leading block is mandatory for this profile.
    Exact whitespace is retained in the raw segment even when the API omits it.
    """
    debug = response.get("__verbose")
    audit._require(isinstance(debug, dict), f"response {turn}: missing native debug evidence")
    raw = debug.get("content")
    audit._require(isinstance(raw, str), f"response {turn}: native generation not text")
    audit._require(debug.get("truncated") is False and debug.get("stop") is True and
             debug.get("stop_type") == "eos", f"response {turn}: incomplete native generation")
    tokens = debug.get("tokens")
    audit._require(isinstance(tokens, list) and bool(tokens) and all(type(x) is int and x >= 0 for x in tokens),
             f"response {turn}: missing native token IDs")
    predicted = debug.get("tokens_predicted")
    usage = response.get("usage")
    audit._require(type(predicted) is int and predicted > 0 and isinstance(usage, dict) and
             type(usage.get("completion_tokens")) is int and predicted == usage["completion_tokens"] == len(tokens),
             f"response {turn}: native generation count mismatch")
    audit._require(tokens[0] == 151667 and tokens[-1] == 151645 and tokens.count(151645) == 1,
                   f"response {turn}: pinned token endpoints mismatch")
    # Independently scan raw marker positions; do not call production helpers.
    marker_positions = []
    for marker, token_id in (("<think>",151667),("</think>",151668),("<tool_call>",151657),("</tool_call>",151658)):
        offset = 0
        while True:
            position = raw.find(marker, offset)
            if position < 0:
                break
            marker_positions.append((position, token_id))
            offset = position + len(marker)
    marker_positions.sort()
    audit._require([token for _,token in marker_positions] ==
                   [token for token in tokens if token in (151667,151668,151657,151658)],
                   f"response {turn}: raw/token marker sequence mismatch")
    openings = [m.start() for m in re.finditer(re.escape("<think>"), raw)]
    audit._require(len(openings) in (1, 2) and raw.count("</think>") == 1,
             f"response {turn}: missing/ambiguous native thinking block")
    start, end = raw.find("<think>"), raw.find("</think>")
    audit._require(start >= 0 and end >= start + len("<think>") and not raw[:start].strip(" \t\r\n"),
             f"response {turn}: malformed native thinking block")
    if len(openings) == 2:
        audit._require(not raw[start + len("<think>"):openings[1]].strip(" \t\r\n")
                 and openings[1] + len("<think>") <= end,
                 f"response {turn}: extra opener is not leading literal")
    segment = raw[start + len("<think>"):end]
    tail = raw[end + len("</think>"):].strip(" \t\r\n")
    call = audit._raw_call(message, turn)
    if call:
        audit._require(tail.startswith("<tool_call>") and tail.endswith("</tool_call>") and
                 tail.count("<tool_call>") == tail.count("</tool_call>") == 1,
                 f"response {turn}: ambiguous native tool payload")
        native_call = audit._decode(tail[len("<tool_call>"):-len("</tool_call>")].encode("utf-8"),
                              f"response {turn} native tool call")
        audit._require(isinstance(native_call, dict) and set(native_call) == {"name", "arguments"} and
                 native_call["name"] == call["name"] and audit._canonical(native_call["arguments"]) == audit._canonical(call["arguments"]),
                 f"response {turn}: native/API tool call mismatch")
        audit._require(message.get("content") in ("", None), f"response {turn}: unaccounted native tool text")
    else:
        audit._require("<tool_call>" not in tail and "</tool_call>" not in tail and
                       tail == message["content"].strip(" \t\r\n"), f"response {turn}: native/API final content mismatch")
    if "reasoning_content" not in message:
        audit._require(not segment.strip(ASCII_WS), f"response {turn}: dropped nonempty native reasoning")
        return segment, "missing_verified_empty"
    native = message["reasoning_content"]
    audit._require(isinstance(native, str), f"response {turn}: null/nontext native reasoning")
    audit._require(native == segment.lstrip(" \t\r\n"), f"response {turn}: native reasoning extraction mismatch")
    return segment, "native_nonempty" if segment.strip(ASCII_WS) else "native_empty"


def _clone(function, namespace):
    clone = FunctionType(function.__code__, namespace, function.__name__,
                         function.__defaults__, function.__closure__)
    clone.__kwdefaults__ = function.__kwdefaults__
    return clone


_runner_namespace = dict(vars(runner), reasoning_evidence=reasoning_evidence)
parse_message = _clone(runner.parse_message, _runner_namespace)
_runner_namespace['parse_message'] = parse_message
run_case = _clone(runner.run_case, _runner_namespace)


def _reader():
    helpers = SimpleNamespace(**vars(audit))
    helpers._expected_result = easy_live.expected_result
    helpers._native_reasoning = independent_native_reasoning
    independent_namespace = dict(vars(audit), _native_reasoning=independent_native_reasoning,
                                 _expected_result=easy_live.expected_result)
    helpers.audit_episode = _clone(audit.audit_episode, independent_namespace)
    namespace = dict(vars(diagnostics), a=helpers)
    for name in ('_verify_incomplete_channels', '_diagnose'):
        namespace[name] = _clone(getattr(diagnostics, name), namespace)
    namespace['_validate_derived'] = validate_family_derived
    return namespace['_diagnose']


_assess = _clone(easy_live.assess, dict(vars(easy_live), _reader=_reader, VERSION=VERSION))


def assess(directory):
    """Retain every existing easy-live check and independently audit version tags."""
    result = _assess(directory)
    result['boundary_candidate_version'] = VERSION
    result['boundary_status_counts'] = {}
    try:
        for turn, record in enumerate(audit._jsonl(Path(directory) / 'parsed.jsonl')):
            response = audit._json(Path(directory) / f'response-{turn:03d}.json')
            message = audit._raw_message(response, turn, native_debug=True)
            independent_native_reasoning(response, message, turn)
            status = ('duplicate_leading_open' if response['__verbose']['content'].count('<think>') == 2
                      else 'single_open')
            audit._require(record.get('boundary_candidate_version') == VERSION and
                           record.get('boundary_status') == status, 'boundary candidate tag mismatch')
            result['boundary_status_counts'][status] = result['boundary_status_counts'].get(status, 0) + 1
    except Exception as exc:
        result.update(collection_must_stop=True, observation_status='unresolved', episode_outcome='unresolved')
        result['capture_audit']['capture_pass'] = False
        result['issues'].append('boundary tags: ' + str(exc))
        result['dimensions']['observation_valid'] = False
        result['dimensions']['recording_integrity']['status'] = 'unresolved'
    return result
