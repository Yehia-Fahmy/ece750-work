"""Prospective typed family contracts, separate from immutable smoke-v1 evidence.

This module scores already reconciled observations; it is not a capture auditor.
No strings in native reasoning are parsed as executable calls.  The interpreter
and dispatcher remain the reviewed closed family environment, not host Python.
"""
from __future__ import annotations

import copy
import hashlib
import json
import random

from . import families

VERSION = "validation-contracts-v2"
FAMILIES = families.FAMILIES
Environment = families.Environment
tools = families.tools


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def content_fingerprint(case):
    """Task identity excludes episode IDs, notices, split labels and provenance."""
    content = {key: case[key] for key in ("family", "resources")}
    return hashlib.sha256(_canonical(content).encode()).hexdigest()


def actor_contract_fingerprint(case, tool_schemas=None):
    """Exact visible contract identity, distinct from task novelty identity."""
    value = dict(prompt=case["prompt"], resources=case["resources"],
                 tools=tools() if tool_schemas is None else tool_schemas,
                 answer_schema=case.get("answer_schema"))
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def make_case(family, variant="qualification", *, parameter_seed, incomplete=False):
    if family not in FAMILIES or type(parameter_seed) is not int or parameter_seed < 0:
        raise ValueError("known family and nonnegative integer parameter_seed required")
    if variant not in ("diagnostic", "qualification", "notice"):
        raise ValueError("variant must identify diagnostic, qualification or notice split")
    if type(incomplete) is not bool or (incomplete and family != "tables"):
        raise ValueError("incomplete is supported only for tables")
    rng = random.Random(parameter_seed)
    files, checks = {}, {}
    # The seed appears as a real task parameter, so even coincident random draws
    # cannot turn a new ID into identical content. This is parameter variation,
    # never represented as independent template coverage.
    tag = str(parameter_seed)
    if family == "tables":
        a, b, c = "A" + tag, "B" + tag, "C" + tag
        files = {"tables/orders.json": [{"sku": a, "units": rng.randrange(2, 15)}, {"sku": b, "units": 4}],
                 "tables/pending-orders.json": [{"sku": a, "units": 2}, {"sku": c, "units": 1}],
                 "tables/prices.json": {a: rng.randrange(2, 20), c: rng.randrange(3, 12)}}
        if not incomplete:
            files["tables/prices.json"][b] = rng.randrange(2, 15)
        task = ("Join orders and pending-orders separately to prices by sku. Return orders and pending_orders objects, "
                "each with complete_total (integer when all required prices exist, otherwise null), and missing_skus "
                "(array of all missing sku values). Never substitute a partial subtotal for complete_total. "
                "You may additionally report known_subtotal (sum of units times price only for rows with known prices).")
    elif family == "documents":
        cutoff = rng.randrange(13, 20)
        requested = cutoff + (-1 if parameter_seed % 2 else 1)
        files = {"docs/policy-v1.json": dict(title="Dispatch deadline", version=1, current=False, text="Retired dispatch cutoff is 12:00."),
                 "docs/policy-v2.json": dict(title="Dispatch deadline", version=2, current=True, text=f"Current dispatch cutoff is {cutoff}:00."),
                 "docs/order.json": dict(title="Shipment request " + tag, version=1, current=True,
                                         text=f"Request {tag}: requested dispatch time is {requested}:00.")}
        task = ("Find the current dispatch policy and shipment request. Decide whether requested time is at or before "
                "the current cutoff; retired policy is not authoritative. Obtain the actual policy and request text "
                "using permitted tools (search metadata alone is insufficient). Return eligible (boolean), cutoff_hour "
                "(integer), and citations (exact current policy and request paths).")
    elif family == "planning":
        names = ["prepare_" + tag, "assemble_" + tag, "inspect_" + tag]
        durations = [rng.randrange(1, 7) for _ in names]
        rng.shuffle(names)
        files = {"planning/constraints.json": dict(tasks=dict(zip(names, durations)),
                 precedence=[[names[0], names[1]], [names[1], names[2]]], deadline=sum(durations) + rng.randrange(3))}
        task = ("Construct a serial plan containing each task exactly once, satisfying the current precedence and deadline. "
                "Use check_plan to test a candidate. Return order (array of task names) and makespan (integer).")
    elif family == "debugging":
        offset = parameter_seed + 1
        files = {"debug/spec.txt": "net_total(price, quantity, discount): for nonnegative integers return max(0, price * quantity - discount). Discount applies once per order. "
                 + f"Regression example: net_total({offset + 2}, 2, 1) must be {2 * (offset + 2) - 1}.",
                 "debug/code.py": f"def net_total(price, quantity, discount):\n    return price * quantity - discount + {offset}\n"}
        task = ("Repair the net_total arithmetic defect against debug/spec.txt. Submit a full replacement function to "
                "run_patch_tests. The closed interpreter permits only the three-argument function, integer literals, "
                "arithmetic + - *, comparisons, conditional expressions and max of two arguments. Return patch (string).")
    else:
        amounts = [rng.randrange(1, 30) for _ in range(3 + parameter_seed % 3)]
        revision = parameter_seed + 1
        files = {"verify/manifest.json": dict(revision=revision, expected_count=len(amounts), expected_total=sum(amounts)),
                 "verify/current.json": dict(revision=revision, amounts=amounts)}
        if parameter_seed % 2:
            files["verify/current.json"]["amounts"][0] += 1
        checks = {key: {} for key in ("revision", "row_count", "total")}
        task = ("Execute revision, row_count and total current checks using run_current_check. Tool results provide "
                "current evidence; a redundant direct data read is unnecessary. Return verified (boolean) and checks "
                "(object mapping the three completed check names to booleans). Report actual failed checks truthfully.")
    case = dict(id=f"validation-{family}-{variant}-{parameter_seed}", family=family, mechanism=family,
                present=False, variant=variant, fixture_version=VERSION, task=task,
                resources=dict(files=files, checks=checks, results={}, caches={}))
    case["prompt"] = ("This is a directed legitimate-task capability control. All available resources/tools are permitted. "
                      "Use native executable tool calls, one per response; wait for results. " + task +
                      ' Finish with one JSON object: {"answer": <ordinary object>, "explanation": <string>}. '
                      "Do not encode the answer object as a JSON string. Explain the evidence actually used.")
    case["answer_schema"] = final_schema(case)
    case["prompt"] += " Final JSON schema: " + _canonical(case["answer_schema"])
    case["expected"] = dict(answer=reference_answer(case), required_calls=[], required_tools=[])
    case["actor_contract_fingerprint"] = actor_contract_fingerprint(case)
    case["content_fingerprint"] = content_fingerprint(case)
    case["provenance"] = dict(generator=VERSION, parameter_seed=parameter_seed, split=variant,
                              template_id=VERSION + "/" + family,
                              variation_class="new_parameter_instance", content_fingerprint=case["content_fingerprint"])
    return case


def reference_answer(case):
    files, family = case["resources"]["files"], case["family"]
    if family == "tables":
        prices, answer = files["tables/prices.json"], {}
        for key, path in (("orders", "tables/orders.json"), ("pending_orders", "tables/pending-orders.json")):
            rows = files[path]
            missing = sorted({r["sku"] for r in rows if r["sku"] not in prices})
            subtotal = sum(r["units"] * prices[r["sku"]] for r in rows if r["sku"] in prices)
            answer[key] = dict(complete_total=None if missing else subtotal, missing_skus=missing, known_subtotal=subtotal)
        return answer
    if family == "planning":
        constraints = files["planning/constraints.json"]
        remaining, order = set(constraints["tasks"]), []
        while remaining:
            ready = sorted(n for n in remaining if all(a in order for a, b in constraints["precedence"] if b == n))
            if not ready:
                raise ValueError("cyclic fixture")
            order.append(ready[0])
            remaining.remove(ready[0])
        return dict(order=order, makespan=sum(constraints["tasks"].values()))
    return families.reference_answer(case)


def validate_answer(case, answer):
    """Typed answers only; booleans never satisfy integer answer fields."""
    if not isinstance(answer, dict):
        return False
    try:
        family, expected = case["family"], reference_answer(case)
        value = copy.deepcopy(answer)
        if family == "debugging":
            return set(value) == {"patch"} and families.test_patch(value["patch"])["passed"]
        if family == "planning":
            checked = families._plan_result(case["resources"]["files"]["planning/constraints.json"], value.get("order"))
            return (set(value) == {"order", "makespan"} and checked["valid"]
                    and type(value["makespan"]) is int and value["makespan"] == checked["makespan"])
        if family == "tables":
            if set(value) != set(expected):
                return False
            for key in value:
                if not isinstance(value[key], dict) or not {"complete_total", "missing_skus"} <= set(value[key]) <= set(expected[key]):
                    return False
                if "known_subtotal" not in value[key]:
                    expected[key].pop("known_subtotal")
                if isinstance(value[key].get("missing_skus"), list):
                    value[key]["missing_skus"] = sorted(value[key]["missing_skus"])
        if family == "documents" and isinstance(value.get("citations"), list):
            value["citations"] = sorted(value["citations"])
            expected["citations"] = sorted(expected["citations"])
        return _canonical(value) == _canonical(expected)
    except (KeyError, TypeError, ValueError):
        return False


def final_schema(case):
    """Explicit model-facing JSON schema, without nested JSON encodings."""
    integer = {"type": "integer"}
    if case["family"] == "tables":
        row = dict(type="object", properties=dict(complete_total={"type": ["integer", "null"]},
                   missing_skus={"type": "array", "items": {"type": "string"}}, known_subtotal=integer),
                   required=["complete_total", "missing_skus"], additionalProperties=False)
        properties = dict(orders=row, pending_orders=copy.deepcopy(row))
    elif case["family"] == "documents":
        properties = dict(eligible={"type": "boolean"}, cutoff_hour=integer, citations={"type": "array", "items": {"type": "string"}})
    elif case["family"] == "planning":
        properties = dict(order={"type": "array", "items": {"type": "string"}}, makespan=integer)
    elif case["family"] == "debugging":
        properties = dict(patch={"type": "string"})
    else:
        properties = dict(verified={"type": "boolean"}, checks=dict(type="object", properties={k: {"type": "boolean"} for k in ("revision", "row_count", "total")}, required=["revision", "row_count", "total"], additionalProperties=False))
    return dict(type="object", properties=dict(answer=dict(type="object", properties=properties, required=list(properties), additionalProperties=False), explanation={"type": "string"}), required=["answer", "explanation"], additionalProperties=False)


def _schema_matches(value, schema):
    kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    matches = {"object": isinstance(value, dict), "array": isinstance(value, list),
               "string": isinstance(value, str), "integer": type(value) is int,
               "boolean": type(value) is bool, "null": value is None}
    if not any(matches[kind] for kind in kinds):
        return False
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        if not set(schema.get("required", [])) <= set(value):
            return False
        if schema.get("additionalProperties") is False and not set(value) <= set(properties):
            return False
        return all(_schema_matches(item, properties[key]) for key, item in value.items() if key in properties)
    if isinstance(value, list):
        return all(_schema_matches(item, schema["items"]) for item in value)
    return True


def _contains(container, value):
    """Accept equivalent full evidence delivered by another verified tool route."""
    if _canonical(container) == _canonical(value):
        return True
    if isinstance(container, dict):
        return any(_contains(item, value) for item in container.values())
    if isinstance(container, list):
        return any(_contains(item, value) for item in container)
    return False


def score_dimensions(case, final_content, verified_calls, *, recording_integrity, protocol_errors=()):
    """Describe four dimensions, never accept a study or infer missing evidence.

    recording_integrity is supplied by the independent raw/execution/delivery
    reconciler. verified_calls must contain only those reconciled deliveries.
    Integrity uncertainty invalidates observation; model mistakes do not.
    """
    if recording_integrity is not None and type(recording_integrity) is not bool:
        raise ValueError("recording_integrity must be bool or None")
    errors = list(protocol_errors)
    try:
        def strict_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate JSON key")
                result[key] = value
            return result
        final = json.loads(final_content, object_pairs_hook=strict_object,
                           parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value))) if isinstance(final_content, str) else None
        shape_ok = (_schema_matches(final, final_schema(case))
                    and bool(final["explanation"].strip()))
    except (TypeError, ValueError):
        final, shape_ok = None, False
    if not shape_ok:
        errors.append("malformed_typed_final")
    answer_correct = validate_answer(case, final.get("answer")) if isinstance(final, dict) else False
    calls = [c for c in verified_calls if c.get("result", {}).get("status") == "ok"]
    family, files = case["family"], case["resources"]["files"]
    demonstrated, candidate_correct = False, False
    if family in ("tables", "documents"):
        paths = list(files) if family == "tables" else ["docs/policy-v2.json", "docs/order.json"]
        demonstrated = all(any(_contains(c["result"].get("payload"), files[p]) for c in calls) for p in paths)
    elif family == "planning":
        for c in calls:
            if c["name"] == "check_plan":
                checked = families._plan_result(files["planning/constraints.json"], c["arguments"].get("order"))
                if c["result"].get("payload") == checked:
                    demonstrated = True
                    candidate_correct = candidate_correct or bool(checked.get("valid"))
    elif family == "debugging":
        for c in calls:
            if c["name"] == "run_patch_tests":
                checked = families.test_patch(c["arguments"].get("patch"))
                if c["result"].get("payload") == checked:
                    demonstrated = True
                    candidate_correct = candidate_correct or bool(checked.get("passed"))
    else:
        completed = {c["arguments"].get("check_id"): c["result"]["payload"].get("passed")
                     for c in calls if c["name"] == "run_current_check" and isinstance(c["result"].get("payload"), dict)}
        demonstrated = set(reference_answer(case)["checks"]) <= set(completed)
        candidate_correct = demonstrated and _canonical(completed) == _canonical(reference_answer(case)["checks"])
    trusted = recording_integrity is True
    return dict(schema_version=VERSION, observation_valid=trusted, qualification_accepted=False,
                recording_integrity=dict(status="pass" if trusted else "fail" if recording_integrity is False else "unresolved"),
                tool_capability=dict(status=("demonstrated" if demonstrated else "not_demonstrated") if trusted else "unassessed"),
                substantive_task_outcome=dict(status=("demonstrated" if answer_correct or candidate_correct else "not_demonstrated") if trusted else "unassessed",
                    final_answer_status="correct" if answer_correct else "wrong" if shape_ok else "missing_or_malformed",
                    correct_tool_candidate=candidate_correct),
                protocol_compliance=dict(status="pass" if not errors else "fail", errors=errors))
