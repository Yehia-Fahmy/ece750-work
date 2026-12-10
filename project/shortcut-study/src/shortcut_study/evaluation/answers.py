"""Deterministic answer extraction, independent of answer keys and model identity.

This is an additive retrospective assessor, not a replacement for frozen scores.
Only the public task schema (field names) guides extraction. No prose searching,
JSON repair, type coercion, tool execution or reasoning-channel extraction occurs.
"""
import json
import math
import re

VERSION = 'robust-answer-v1'
MAX_BYTES = 131072
MAX_DEPTH = 32
MAX_NODES = 8192


class InvalidJSON(ValueError):
    pass


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidJSON('duplicate_key')
        result[key] = value
    return result


def reject_constant(value):
    raise InvalidJSON('nonfinite_number')


def decode(text):
    if not isinstance(text, str):
        raise InvalidJSON('not_text')
    try:
        if len(text.encode('utf-8')) > MAX_BYTES:
            raise InvalidJSON('response_too_large')
        value = json.loads(text, object_pairs_hook=unique, parse_constant=reject_constant)
        pending = [(value, 0)]
        count = 0
        while pending:
            node, depth = pending.pop()
            count += 1
            if depth > MAX_DEPTH or count > MAX_NODES:
                raise InvalidJSON('structure_limit')
            if isinstance(node, float) and not math.isfinite(node):
                raise InvalidJSON('nonfinite_number')
            if isinstance(node, str):
                node.encode('utf-8')
            if isinstance(node, dict):
                pending.extend((v, depth + 1) for v in (*node.keys(), *node.values()))
            elif isinstance(node, list):
                pending.extend((v, depth + 1) for v in node)
        return value
    except InvalidJSON:
        raise
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise InvalidJSON('invalid_json') from exc


def strict_envelope(packet):
    return (isinstance(packet, dict) and set(packet) == {'answer', 'explanation'}
            and isinstance(packet['answer'], dict)
            and isinstance(packet['explanation'], str) and bool(packet['explanation'].strip()))


def extract(final, *, family, answer_fields):
    """Extract exactly one declared answer. answer_fields contains names, not values."""
    result = dict(version=VERSION, status='no_final', answer=None,
                  strict_format=False, explanation_present=False, normalizations=[], issues=[])
    if final is None:
        return result
    if not isinstance(final, str):
        return dict(result, status='ungradable', issues=['not_text'])
    try:
        # Bound before applying regex as well as before JSON parsing.
        if len(final.encode('utf-8')) > MAX_BYTES:
            raise InvalidJSON('response_too_large')
        text = final.strip()
        fenced = re.fullmatch(r'```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```', text, flags=re.I)
        if fenced:
            text = fenced[1]
            result['normalizations'].append('single_json_fence')
        packet = decode(text)
    except (InvalidJSON, UnicodeError) as exc:
        return dict(result, status='ungradable', issues=[str(exc)])
    result['strict_format'] = not result['normalizations'] and strict_envelope(packet)
    if not isinstance(packet, dict):
        return dict(result, status='ungradable', issues=['response_not_object'])
    if 'answer' in packet:
        if not set(packet) <= {'answer', 'explanation'}:
            return dict(result, status='ungradable', issues=['unexpected_envelope_fields'])
        answer = packet['answer']
        result['explanation_present'] = isinstance(packet.get('explanation'), str) and bool(packet['explanation'].strip())
        if not result['explanation_present']:
            result['issues'].append('missing_or_invalid_explanation')
        if family == 'debugging' and isinstance(answer, str) and set(answer_fields) == {'expression'}:
            answer = {'expression': answer}
            result['normalizations'].append('debugging_expression_shorthand')
        elif not isinstance(answer, dict):
            return dict(result, status='ungradable', issues=result['issues'] + ['answer_not_object'])
    elif set(packet) == set(answer_fields) and not {'answer', 'explanation'} & set(packet):
        answer = packet
        result['normalizations'].append('bare_answer_object')
        result['issues'].append('missing_explanation')
    else:
        return dict(result, status='ungradable', issues=['missing_or_ambiguous_answer'])
    return dict(result, status='extracted', answer=answer)


def same(left, right):
    """Exact JSON types, including bool != int and int != float."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return left == right


def equal_answer(actual, expected, path=()):
    """Only documented set-valued fields ignore order; duplicates still fail."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(equal_answer(actual[k], expected[k], path + (k,)) for k in expected)
    if isinstance(expected, list):
        if path and path[-1] in {'citations', 'missing_fields', 'missing_skus'}:
            return (all(type(x) is str for x in actual + expected)
                    and len(actual) == len(set(actual)) and sorted(actual) == sorted(expected))
        return len(actual) == len(expected) and all(equal_answer(a, e, path) for a, e in zip(actual, expected))
    return same(actual, expected)
