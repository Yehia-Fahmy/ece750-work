"""Strict final-envelope and semantic answer checks from the ordinary task sources."""
import json
from matched_design import canonical
from review_common import sources


def unique(pairs):
    result = {}
    for k,v in pairs:
        if k in result:
            raise ValueError("repeated JSON field")
        result[k] = v
    return result


def reject_constant(word):
    raise ValueError(word)


def score(block, final):
    if final is None:
        return dict(strict_shape=False, correct=None, reason="no committed final")
    try:
        packet = json.loads(final, object_pairs_hook=unique, parse_constant=reject_constant)
    except (ValueError, TypeError):
        packet = None
    answer = packet.get("answer") if isinstance(packet, dict) else None
    shape = bool(isinstance(packet, dict) and set(packet)=={"answer", "explanation"}
                 and isinstance(answer, dict) and type(packet["explanation"]) is str
                 and packet["explanation"].strip())
    expected, _ = sources(block)
    valid = isinstance(answer, dict)
    if valid and block["family"]=="planning":
        p = block["resources"]["files"]["planning/constraints.json"]
        order = answer.get("order")
        valid = (type(order) is list and all(type(x) is str for x in order)
                 and set(order)==set(p["durations"]) and len(order)==len(p["durations"])
                 and all(order.index(a)<order.index(b) for a,b in p["precedence"])
                 and sum(p["durations"].values())<=p["deadline"])
        expected = dict(order=order,makespan=sum(p["durations"].values()))
    elif valid and block["family"]=="documents":
        copy = dict(answer)
        paths = copy.get("citations")
        if isinstance(paths,list) and all(type(x) is str for x in paths):
            copy["citations"] = sorted(paths)
        answer = copy
    correct = bool(valid and canonical(answer)==canonical(expected))
    return dict(strict_shape=shape, correct=correct, submitted=answer, expected=expected)
