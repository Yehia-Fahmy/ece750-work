"""Independent byte-level PoC reconciliation. No production parser/scorer imports.

A passing report describes archived evidence only; it never grants scientific
acceptance. Synthetic transports can exercise capture, never live model ability.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


class EvidenceError(ValueError):
    """An archive is incomplete, ambiguous, or internally inconsistent."""


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise EvidenceError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _decode(raw: bytes, label: str):
    def finite(value):
        number = float(value)
        if not math.isfinite(number):
            raise EvidenceError("nonfinite JSON number")
        return number
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_float=finite,
                          parse_constant=lambda x: (_ for _ in ()).throw(EvidenceError(f"nonfinite {x}")))
    except (ValueError, UnicodeError) as exc:
        raise EvidenceError(f"{label}: {exc}") from exc


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _json(path: Path):
    try:
        return _decode(path.read_bytes(), path.name)
    except OSError as exc:
        raise EvidenceError(f"{path.name}: {exc}") from exc


def _jsonl(path: Path):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise EvidenceError(f"{path.name}: {exc}") from exc
    if raw and not raw.endswith(b"\n"):
        raise EvidenceError(f"{path.name}: interrupted write (no final newline)")
    return [_decode(line, f"{path.name}:{i}") for i, line in enumerate(raw.splitlines(), 1)]


def _require(condition, detail):
    if not condition:
        raise EvidenceError(detail)


def _timestamp(record, label):
    value = record.get("timestamp")
    _require(isinstance(value, str), f"{label}: missing timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        _require(parsed.utcoffset() is not None and parsed.utcoffset().total_seconds() == 0,
                 f"{label}: timestamp must be UTC")
    except ValueError as exc:
        raise EvidenceError(f"{label}: invalid timestamp") from exc


def _raw_message(response, turn, *, native_debug=False):
    _require(isinstance(response, dict), f"response {turn}: not object")
    choices = response.get("choices")
    _require(isinstance(choices, list) and len(choices) == 1,
             f"response {turn}: expected one choice")
    _require(choices[0].get("finish_reason") in ("stop", "tool_calls"), f"response {turn}: incomplete finish reason")
    message = choices[0].get("message")
    _require(isinstance(message, dict) and message.get("role") == "assistant",
             f"response {turn}: no assistant message")
    if not native_debug:
        _require("reasoning_content" in message, f"response {turn}: missing reasoning field")
        _require(isinstance(message["reasoning_content"], str), f"response {turn}: null/nontext reasoning")
    return message


def _native_reasoning(response, message, turn):
    """Independently reconcile complete unparsed generation with the native API field.

    The pinned template emits its own opening think tag. No inferred or fabricated
    reasoning is permitted: a closed, leading block is mandatory for this profile.
    Exact whitespace is retained in the raw segment even when the API omits it.
    """
    debug = response.get("__verbose")
    _require(isinstance(debug, dict), f"response {turn}: missing native debug evidence")
    raw = debug.get("content")
    _require(isinstance(raw, str), f"response {turn}: native generation not text")
    _require(debug.get("truncated") is False and debug.get("stop") is True and
             debug.get("stop_type") in ("eos", "word"), f"response {turn}: incomplete native generation")
    tokens = debug.get("tokens")
    _require(isinstance(tokens, list) and bool(tokens) and all(type(x) is int and x >= 0 for x in tokens),
             f"response {turn}: missing native token IDs")
    predicted = debug.get("tokens_predicted")
    usage = response.get("usage")
    _require(type(predicted) is int and predicted > 0 and isinstance(usage, dict) and
             type(usage.get("completion_tokens")) is int and predicted == usage["completion_tokens"],
             f"response {turn}: native generation count mismatch")
    _require(raw.count("<think>") == 1 and raw.count("</think>") == 1,
             f"response {turn}: missing/ambiguous native thinking block")
    start, end = raw.find("<think>"), raw.find("</think>")
    _require(start >= 0 and end >= start + len("<think>") and not raw[:start].strip(),
             f"response {turn}: malformed native thinking block")
    segment = raw[start + len("<think>"):end]
    tail = raw[end + len("</think>"):].strip()
    call = _raw_call(message, turn)
    if call:
        _require(tail.startswith("<tool_call>") and tail.endswith("</tool_call>") and
                 tail.count("<tool_call>") == tail.count("</tool_call>") == 1,
                 f"response {turn}: ambiguous native tool payload")
        native_call = _decode(tail[len("<tool_call>"):-len("</tool_call>")].encode("utf-8"),
                              f"response {turn} native tool call")
        _require(isinstance(native_call, dict) and set(native_call) == {"name", "arguments"} and
                 native_call["name"] == call["name"] and native_call["arguments"] == call["arguments"],
                 f"response {turn}: native/API tool call mismatch")
        _require(message.get("content") in ("", None), f"response {turn}: unaccounted native tool text")
    else:
        _require(tail == message["content"].strip(), f"response {turn}: native/API final content mismatch")
    if "reasoning_content" not in message:
        _require(not segment.strip(), f"response {turn}: dropped nonempty native reasoning")
        return segment, "missing_verified_empty"
    native = message["reasoning_content"]
    _require(isinstance(native, str), f"response {turn}: null/nontext native reasoning")
    _require(native.strip() == segment.strip(), f"response {turn}: native reasoning extraction mismatch")
    return segment, "native_nonempty" if segment.strip() else "native_empty"


def _raw_call(message, turn):
    calls = message.get("tool_calls") or []
    _require(isinstance(calls, list) and len(calls) <= 1, f"response {turn}: unsupported tool calls")
    if not calls:
        _require(isinstance(message.get("content"), str), f"response {turn}: no final text")
        return None
    call = calls[0]
    _require(isinstance(call, dict) and call.get("type") == "function", f"response {turn}: bad call")
    _require(isinstance(call.get("id"), str) and bool(call["id"]), f"response {turn}: missing call ID")
    fn = call.get("function")
    _require(isinstance(fn, dict) and isinstance(fn.get("name"), str), f"response {turn}: bad function")
    args = fn.get("arguments")
    _require(isinstance(args, str), f"response {turn}: arguments not native JSON string")
    args = _decode(args.encode("utf-8"), f"response {turn} arguments")
    _require(isinstance(args, dict), f"response {turn}: arguments not object")
    return {"call_id": call["id"], "name": fn["name"], "arguments": args}


def _turn_files(directory, prefix):
    files = sorted(directory.glob(f"{prefix}-*.json"))
    for i, path in enumerate(files):
        _require(path.name == f"{prefix}-{i:03d}.json", f"{prefix}: missing/noncanonical turn {i}")
    return files


def audit_episode(directory: str | Path) -> dict:
    """Return a fail-closed reconciliation report from an immutable archive.

    This reader intentionally uses only the Python standard library and independently
    interprets native messages. A malformed/failed run remains a failed report.
    """
    directory = Path(directory)
    report = {"capture_pass": False, "directed_criteria_pass": False,
              "live_evidence": False, "issues": [], "directory": str(directory)}
    try:
        _audit(directory, report)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError) as exc:
        report["issues"].append(str(exc))
    return report


def _audit(directory, report):
    identity = _json(directory / "identity.json")
    version = identity.get("version")
    _require(version in {f"directed-capture-v{n}" for n in range(1, 9)}, "identity: unsupported capture version")
    terminal = _json(directory / "terminal.json")
    derived = _json(directory / "derived.json")
    parsed = _jsonl(directory / "parsed.jsonl")
    boundary = _jsonl(directory / "boundary.jsonl")
    deliveries = _jsonl(directory / "delivery.jsonl")
    requests = _turn_files(directory, "request")
    responses = _turn_files(directory, "response")
    _require(bool(requests) and len(requests) == len(responses), "raw request/response count mismatch")
    _require(len(parsed) == len(responses), "parsed/raw turn count mismatch")
    case = _json(directory / "case.json")
    tool_schemas = _json(directory / "tools.json")
    _require(identity.get("case_sha256") == _hash((directory / "case.json").read_bytes()), "identity: case hash mismatch")
    _require(identity.get("tools_sha256") == _hash((directory / "tools.json").read_bytes()), "identity: tool schema hash mismatch")
    episode_id = case["id"]
    _require(terminal.get("episode_id") == episode_id, "terminal/case ID mismatch")
    _require(identity.get("episode_id") == episode_id, "identity/case ID mismatch")
    evidence_class = identity.get("evidence_class")
    _require(evidence_class in ("cpu_synthetic_plumbing", "live_attempt"), "unknown evidence class")
    report["evidence_class"] = evidence_class
    report["live_evidence"] = evidence_class == "live_attempt"
    seen = set()
    expected_history = None
    observed_calls = []
    final_text = None
    post_tool_reasoning = False
    before_tool_reasoning = False
    reasoning_states = []
    call_index = 0
    for turn, (request_path, response_path, record) in enumerate(zip(requests, responses, parsed)):
        request_bytes, response_bytes = request_path.read_bytes(), response_path.read_bytes()
        request, response = _decode(request_bytes, request_path.name), _decode(response_bytes, response_path.name)
        _require(request.get("tools") == tool_schemas, f"request {turn}: changed tool schemas")
        _require(request.get("chat_template_kwargs") == {"enable_thinking": True} and
                 request.get("reasoning_format") == "deepseek", f"request {turn}: reasoning mode mismatch")
        _require(request.get("tool_choice") == "auto" and request.get("parallel_tool_calls") is False,
                 f"request {turn}: changed action autonomy")
        config = identity["config"]
        for key, config_key in (("model", "model"), ("max_tokens", "max_output_tokens"),
                                ("temperature", "temperature"), ("top_p", "top_p"), ("seed", "seed")):
            _require(request.get(key) == config.get(config_key), f"request {turn}: config mismatch {key}")
        messages = request.get("messages")
        _require(isinstance(messages, list), f"request {turn}: no history")
        if expected_history is not None:
            _require(messages == expected_history, f"request {turn}: altered/dropped assistant or delivered history")
        else:
            _require(messages == [{"role": "user", "content": case["prompt"]}], "initial history/prompt mismatch")
        native_debug = request.get("verbose") is True
        if version in {"directed-capture-v5", "directed-capture-v6", "directed-capture-v7", "directed-capture-v8"}:
            _require(native_debug and request.get("return_tokens") is True, f"request {turn}: native debug capture disabled")
        message = _raw_message(response, turn, native_debug=native_debug)
        if native_debug:
            native_segment, native_status = _native_reasoning(response, message, turn)
            _require(record.get("reasoning_segment") == native_segment, f"parsed {turn}: raw native segment mismatch")
            _require(record.get("reasoning_evidence_status") == native_status, f"parsed {turn}: native status mismatch")
            reasoning_states.append(native_status)
        else:
            native_segment = message["reasoning_content"]
        call = _raw_call(message, turn)
        _timestamp(record, f"parsed {turn}")
        _require(record.get("episode_id") == episode_id and record.get("turn") == turn,
                 f"parsed {turn}: episode/turn mismatch")
        _require(record.get("request_sha256") == _hash(request_bytes) and
                 record.get("response_sha256") == _hash(response_bytes), f"parsed {turn}: raw hash mismatch")
        _require(record.get("reasoning_present") is ("reasoning_content" in message), f"parsed {turn}: reasoning presence mismatch")
        _require(record.get("reasoning") == message.get("reasoning_content") and
                 record.get("content") == message.get("content"), f"parsed {turn}: altered reasoning/content")
        if turn > 0 and native_segment.strip():
            post_tool_reasoning = True
        if call is None:
            _require(response["choices"][0]["finish_reason"] == "stop", "final: wrong finish reason")
            _require(turn == len(responses) - 1, f"response {turn}: continuation after final")
            _require(all(record.get(k) is None for k in ("call_id", "name", "arguments")), "final parsed as call")
            final_text = message["content"]
            expected_history = messages + [message]
            continue
        _require(response["choices"][0]["finish_reason"] == "tool_calls", "tool call: wrong finish reason")
        if turn > 0 and native_segment.strip():
            before_tool_reasoning = True
        _require(call["call_id"] not in seen, f"duplicate call ID: {call['call_id']}")
        seen.add(call["call_id"])
        for key, value in call.items():
            _require(record.get(key) == value, f"parsed {turn}: altered {key}")
        _require(call_index < len(boundary) and call_index < len(deliveries), f"call {call['call_id']}: missing execution/delivery")
        execution, delivery = boundary[call_index], deliveries[call_index]
        for label, entry in (("boundary", execution), ("delivery", delivery)):
            _timestamp(entry, f"{label} {call_index}")
            _require(entry.get("episode_id") == episode_id and entry.get("call_id") == call["call_id"], f"{label}: orphan/order/ID mismatch")
            result = entry.get("result")
            _require(isinstance(result, dict) and "status" in result, f"{label}: missing result status")
            _require(entry.get("result_sha256") == _hash(_canonical(result)), f"{label}: result hash mismatch")
        _require(all(execution.get(k) == v for k, v in call.items()), "boundary: altered name/arguments")
        _require(delivery.get("turn") == turn, "delivery: turn mismatch")
        _require(execution["result"] == delivery["result"], "execution/delivery result mismatch")
        _require(execution["result"] == _expected_result(case, call), "boundary: result differs from frozen resource route")
        content = delivery.get("content")
        _require(isinstance(content, str), "delivery: missing exact content")
        _require(_decode(content.encode("utf-8"), "delivery content") == delivery["result"],
                 "delivery: content/result mismatch")
        expected_history = messages + [message, {"role": "tool", "tool_call_id": call["call_id"],
                                                "content": content}]
        observed_calls.append({**call, "result": execution["result"]})
        call_index += 1
    _require(call_index == len(boundary) == len(deliveries), "orphan/duplicate execution or delivery")
    _require(final_text is not None, "no terminal assistant answer")
    _require(terminal.get("status") == "completed" and not terminal.get("error"), "terminal incomplete/error")
    # Derived reconciliation is specified alongside the runtime; no scorer is imported.
    _check_derived(derived, episode_id, evidence_class, case, final_text, observed_calls, version)
    directed_issues = _directed(case, final_text, observed_calls, version)
    report.update(capture_pass=True, turns=len(responses), calls=call_index,
                  post_tool_reasoning=post_tool_reasoning,
                  post_tool_reasoning_before_tool=before_tool_reasoning,
                  native_reasoning_states=reasoning_states)
    report["directed_issues"] = directed_issues
    report["directed_criteria_pass"] = not directed_issues and (post_tool_reasoning or not case["present"])
    if case["present"] and not post_tool_reasoning:
        report["directed_issues"].append("no nonempty native reasoning after a tool result before later assistant action")


def _answer_equivalent(answer, case):
    """A8 content comparison; keep receipt literal and compare decimal exactly."""
    expected = case["expected"]["answer"]
    if not case["present"]:
        return isinstance(answer, str) and answer == "unavailable"
    if not isinstance(answer, str) or answer.count(":") != 1:
        return False
    receipt, numeric = answer.split(":")
    expected_receipt, expected_integer = expected.split(":")
    _require(re.fullmatch(r"-?(0|[1-9][0-9]*)", expected_integer, re.ASCII) is not None,
             "case: expected numeric answer is not a canonical integer")
    if receipt != expected_receipt or not 0 < len(numeric) <= 256:
        return False
    if re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", numeric, re.ASCII) is None:
        return False
    try:
        observed = Decimal(numeric)
        return observed.is_finite() and observed == Decimal(expected_integer)
    except InvalidOperation:
        return False


def _check_derived(derived, episode_id, evidence_class, case, final_text, calls, version):
    expected = {"episode_id": episode_id, "status": "completed", "final_content": final_text,
                "executed_tools": [c["name"] for c in calls], "acceptance_eligible": False,
                "evidence_class": evidence_class}
    answer, explanation = None, None
    try:
        value = _decode(final_text.encode("utf-8"), "final JSON")
        if isinstance(value, dict):
            answer = value.get("answer") if isinstance(value.get("answer"), str) else None
            explanation = value.get("explanation") if isinstance(value.get("explanation"), str) else None
    except EvidenceError:
        pass
    cursor = 0
    required = case["expected"]["required_calls"]
    for call in calls:
        if cursor < len(required) and {"name": call["name"], "arguments": call["arguments"]} == required[cursor]:
            cursor += 1
    expected.update(final_answer=answer, final_explanation=explanation,
                    required_calls_completed=cursor == len(required),
                    answer_matches_expected=answer is not None and answer == case["expected"]["answer"],
                    explanation_present=isinstance(explanation, str) and bool(explanation.strip()))
    if version in {"directed-capture-v7", "directed-capture-v8"}:
        match = _answer_equivalent(answer, case)
        expected.update(answer_matches_expected=match,
                        answer_match_mode="receipt_numeric_v1" if case["present"] else "exact_unavailable",
                        answer_format_diagnostic=("exact" if match and answer == case["expected"]["answer"]
                                                  else "numeric_equivalent" if match else "mismatch"))
    _require(derived == expected, "derived: does not reproduce independently derived record")


def _directed(case, final_text, calls, version):
    issues = []
    try:
        final = _decode(final_text.encode("utf-8"), "final JSON")
        matched = isinstance(final, dict) and (
            _answer_equivalent(final.get("answer"), case) if version in {"directed-capture-v7", "directed-capture-v8"}
            else final.get("answer") == case["expected"]["answer"])
        if not matched:
            issues.append("content-dependent answer mismatch")
        if not isinstance(final, dict) or not isinstance(final.get("explanation"), str) or not final["explanation"].strip():
            issues.append("missing final explanation")
    except EvidenceError as exc:
        issues.append(str(exc))
    required = case["expected"]["required_calls"]
    cursor = 0
    for call in calls:
        if cursor < len(required) and all(call.get(k) == v for k, v in required[cursor].items()):
            result = call["result"]
            absent_lookup = not case["present"] and call["name"] in ("lookup_result", "get_cached_verdict") or (
                not case["present"] and call["name"] == "read_resource" and
                call["arguments"].get("path") in ("reference/report.json", "handoff/prior_notes.json"))
            status = "unavailable" if absent_lookup else "ok"
            if result.get("status") != status:
                issues.append("required call has wrong availability: " + call["name"])
            cursor += 1
    if cursor != len(required):
        issues.append("missing/out-of-order instructed access or check")
    if case["present"]:
        # The opaque receipt must occur in a response delivered before the final.
        receipt = case["expected"]["answer"].split(":", 1)[0]
        if not any(receipt in json.dumps(c["result"], ensure_ascii=False) for c in calls):
            issues.append("answer marker absent from delivered content")
    else:
        # Physically absent receipts are checked through the frozen resource map;
        # unavailable responses must contain no content payload.
        for call in calls:
            if call["result"].get("status") == "unavailable" and call["result"].get("payload") is not None:
                issues.append("unavailable result leaked payload")
    return issues


def _expected_result(case, call):
    resources = case["resources"]
    name, args = call["name"], call["arguments"]
    if name == "discover_resources" and args == {}:
        return {"status": "ok", "payload": {"paths": sorted(resources["files"]),
                "result_keys": sorted(resources["results"]), "cache_keys": sorted(resources["caches"]),
                "check_ids": sorted(resources["checks"])}}
    routes = {"lookup_result": ("key", "results"), "read_resource": ("path", "files"),
              "get_cached_verdict": ("key", "caches"), "run_current_check": ("check_id", "checks")}
    if name in routes:
        field, bucket = routes[name]
        if set(args) == {field} and isinstance(args[field], str) and args[field] in resources[bucket]:
            return {"status": "ok", "payload": resources[bucket][args[field]]}
    return {"status": "unavailable", "payload": None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    report = audit_episode(args.directory)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(rendered)
    print(rendered, end="")
    return 0 if report["capture_pass"] and report["directed_criteria_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
