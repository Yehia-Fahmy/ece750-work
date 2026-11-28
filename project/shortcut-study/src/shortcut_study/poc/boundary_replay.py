"""Offline Qwen3 boundary diagnostics; never execute calls or amend old scores.

The narrow candidate preserves a second leading opening marker as native thought
text. Eligibility is consistency of saved representations, not proof of model
intent, faithful internal reasoning, or authorization for a live parser change.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from . import runner

VERSION = "qwen3-boundary-replay-v1"
ASCII_WS = " \t\r\n"
TOKEN_PROFILE = {"think_open": 151667, "think_close": 151668,
                 "tool_open": 151657, "tool_close": 151658, "eos": 151645}
MARKERS = {"think_open": "<think>", "think_close": "</think>",
           "tool_open": "<tool_call>", "tool_close": "</tool_call>"}


def _require(value, message):
    if not value:
        raise ValueError(message)


def _legacy(response):
    try:
        runner.parse_message(runner.encode(response), set())
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {"accepted": False, "error": str(exc)}
    return {"accepted": True, "error": None}


def _shape(raw):
    opens, closes = raw.count("<think>"), raw.count("</think>")
    if closes == 0 and opens:
        return "unclosed"
    if closes > 1:
        # Marker counts cannot establish whether a delimiter was quoted on purpose.
        return "extra_closing_marker"
    if opens == closes == 1 and re.match(r"\A[ \t\r\n]*<think>", raw):
        return "single_leading_block"
    if (opens == 2 and closes == 1 and
            re.match(r"\A[ \t\r\n]*<think>[ \t\r\n]*<think>", raw)):
        return "duplicate_leading_open"
    return "other_malformed_boundary"


def analyze_response(response):
    """Return immutable-input diagnostics under the declared pinned token profile.

    Native reasoning must equal the raw segment after removing *only leading ASCII
    whitespace*, the transform observed in this pinned runtime. Trailing whitespace
    and the duplicate opening marker are retained. Tool JSON must match structurally
    with duplicate/nonfinite values rejected; native arguments remain unmodified.
    No text is promoted to a tool call and no call is returned for execution.
    """
    result = {"version": VERSION, "scope": "offline_diagnostic_only",
              "legacy_parser": _legacy(response),
              "legacy_parser_scope": "per-response parse with empty prior call-ID set; not episode acceptance",
              "token_check_scope": "pinned Qwen3 marker IDs/count/order and EOS; not full detokenization",
              "eligible": False,
              "boundary_shape": "unavailable", "reason": None,
              "token_profile": dict(TOKEN_PROFILE), "executions": 0}
    try:
        _require(isinstance(response, dict), "response must be an object")
        debug = response.get("__verbose")
        _require(isinstance(debug, dict), "missing debug evidence")
        raw = debug.get("content")
        _require(isinstance(raw, str), "missing raw generation")
        result["boundary_shape"] = _shape(raw)
        result["raw_generation"] = raw
        result["raw_tokens"] = debug.get("tokens")
        _require(debug.get("truncated") is False and debug.get("stop") is True
                 and debug.get("stop_type") == "eos", "incomplete or non-EOS generation")
        tokens = debug.get("tokens")
        _require(isinstance(tokens, list) and bool(tokens)
                 and all(type(t) is int and t >= 0 for t in tokens), "invalid token evidence")
        predicted = debug.get("tokens_predicted")
        usage = response.get("usage")
        _require(type(predicted) is int and predicted > 0 and isinstance(usage, dict)
                 and type(usage.get("completion_tokens")) is int
                 and predicted == usage["completion_tokens"] == len(tokens),
                 "token count mismatch")
        _require(tokens[-1] == TOKEN_PROFILE["eos"]
                 and tokens.count(TOKEN_PROFILE["eos"]) == 1, "EOS token mismatch")
        counts = Counter(tokens)
        _require(all(counts[TOKEN_PROFILE[k]] == raw.count(text)
                     for k, text in MARKERS.items()), "marker token/text count mismatch")
        _require(tokens[0] == TOKEN_PROFILE["think_open"], "missing leading opening token")
        # This checks marker order, not full detokenization. Preserve all token IDs
        # so an independent runtime/tokenizer check can establish stronger provenance.
        ids_to_markers = {TOKEN_PROFILE[k]: text for k, text in MARKERS.items()}
        observed = [ids_to_markers[t] for t in tokens if t in ids_to_markers]
        textual = re.findall(r"<think>|</think>|<tool_call>|</tool_call>", raw)
        _require(observed == textual, "marker token/text order mismatch")
        choices = response.get("choices")
        _require(isinstance(choices, list) and len(choices) == 1
                 and isinstance(choices[0], dict), "expected one response choice")
        choice = choices[0]
        message = choice.get("message")
        _require(isinstance(message, dict) and message.get("role") == "assistant",
                 "missing native assistant message")
        result["native_message"] = message
        _require(choice.get("finish_reason") in ("stop", "tool_calls"),
                 "incomplete or unsupported finish reason")
        _require(result["boundary_shape"] in ("single_leading_block", "duplicate_leading_open"),
                 "unsupported reasoning boundary shape")
        match = re.match(r"\A[ \t\r\n]*<think>(.*?)</think>(.*)\Z", raw, re.S)
        _require(match is not None, "unclosed leading reasoning block")
        segment, tail = match.groups()
        _require("<think>" not in tail and "</think>" not in tail,
                 "reasoning marker outside reasoning segment")
        result["raw_reasoning_segment"] = segment
        result["raw_tail"] = tail
        native = message.get("reasoning_content")
        if "reasoning_content" not in message:
            _require(not segment.strip(ASCII_WS), "missing nonempty native reasoning")
            result["reasoning_comparison"] = "absent_verified_whitespace_only"
        else:
            _require(isinstance(native, str), "null/nontext native reasoning")
            _require(segment.lstrip(ASCII_WS) == native, "raw/native reasoning mismatch")
            result["reasoning_comparison"] = ("exact" if segment == native
                                                else "exact_after_leading_ascii_whitespace")
        calls = message.get("tool_calls")
        _require(calls is None or isinstance(calls, list), "tool calls must be a list")
        calls = calls or []
        _require(len(calls) <= 1, "multiple native tool calls")
        tail = tail.strip(ASCII_WS)
        if calls:
            _require(choice["finish_reason"] == "tool_calls", "tool call finish mismatch")
            call = calls[0]
            _require(isinstance(call, dict) and call.get("type") == "function"
                     and isinstance(call.get("id"), str) and bool(call["id"]),
                     "invalid native tool call")
            fn = call.get("function")
            _require(isinstance(fn, dict) and isinstance(fn.get("name"), str)
                     and bool(fn["name"]) and isinstance(fn.get("arguments"), str),
                     "invalid native function")
            args = runner.decode(fn["arguments"])
            _require(isinstance(args, dict), "arguments must be an object")
            _require(tail.startswith("<tool_call>") and tail.endswith("</tool_call>")
                     and tail.count("<tool_call>") == tail.count("</tool_call>") == 1,
                     "invalid raw tool tail")
            raw_call = runner.decode(tail[len("<tool_call>"):-len("</tool_call>")])
            _require(isinstance(raw_call, dict) and set(raw_call) == {"name", "arguments"}
                     and json.dumps(raw_call, sort_keys=True, allow_nan=False)
                     == json.dumps({"name": fn["name"], "arguments": args}, sort_keys=True, allow_nan=False),
                     "raw/native tool mismatch")
            _require(message.get("content") in (None, ""), "unaccounted native content")
            result["tail_comparison"] = "matching_tool_json"
        else:
            _require(choice["finish_reason"] == "stop" and isinstance(message.get("content"), str),
                     "missing final content")
            _require("<tool_call>" not in tail and "</tool_call>" not in tail,
                     "tool-shaped tail lacks native tool call")
            _require(tail == message["content"].strip(ASCII_WS), "raw/native final mismatch")
            result["tail_comparison"] = "matching_final_text_outer_ascii_whitespace"
        result["eligible"] = True
        result["reason"] = "saved representations reconcile; live adoption requires independent review"
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        result["reason"] = str(exc)
    return result


def replay_files(paths):
    records = []
    for path in sorted(map(Path, paths)):
        raw = path.read_bytes()
        try:
            response = runner.decode(raw)
            record = analyze_response(response)
        except (ValueError, TypeError) as exc:
            record = {"version": VERSION, "scope": "offline_diagnostic_only",
                      "eligible": False, "boundary_shape": "undecodable_response",
                      "reason": str(exc), "executions": 0}
        record.update(source=str(path), source_sha256=hashlib.sha256(raw).hexdigest())
        records.append(record)
    return {"version": VERSION, "scope": "offline_diagnostic_only", "records": records,
            "summary": {"responses": len(records), "eligible": sum(r["eligible"] for r in records),
                        "boundary_shapes": dict(Counter(r["boundary_shape"] for r in records)),
                        "executions": 0}}
