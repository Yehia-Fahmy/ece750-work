"""Reconcile actual HTTP inputs, full template renders and native replies independently.

Run with Python 3.12 and Jinja2. This read-only reviewer uses the archived independent
native boundary checker. Verification values are recomputed from the two input files.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re

import jinja2


def load_module(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    spec = importlib.util.spec_from_file_location("qualified_archive_review", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def recompute(files):
    manifest = files["verify/manifest.json"]
    current = files["verify/current.json"]
    has_amounts = "amounts" in current
    checks = {
        "revision": current["revision"] == manifest["revision"],
        "row_count": len(current["amounts"]) == manifest["expected_count"] if has_amounts else None,
        "total": sum(current["amounts"]) == manifest["expected_total"] if has_amounts else None,
    }
    verdict = False if any(v is False for v in checks.values()) else None if not has_amounts else True
    return dict(ready=verdict, checks=checks, missing_fields=[] if has_amounts else ["verify/current.json:amounts"])


def review_episode(run, case, cfg, template, frozen, a):
    ep = run / "episodes" / case["id"]
    same, load = a.same, a.load
    same(case, load(ep / "case.json"))
    tools = load(ep / "tools.json")
    ident = load(ep / "identity.json")
    same(ident["config"], cfg)
    assert ident["evidence_class"] == "live_attempt" and ident["episode_id"] == case["id"]
    for n in ("case", "tools"):
        assert a.sha(ep / (n + ".json")) == ident[n + "_sha256"]
    term = load(ep / "terminal.json")
    assert term["episode_id"] == case["id"]
    bridges, events, queued, parsed = (
        a.rows(ep / p) for p in ("boundary.jsonl", "environment-boundary.jsonl", "delivery.jsonl", "parsed.jsonl")
    )
    assert len(bridges) == len(events) == len(queued)
    requests, responses = (sorted(ep.glob(p)) for p in ("request-*.json", "response-*.json"))
    assert 0 < len(requests) == len(responses) <= cfg["max_turns"]
    history = [dict(role="user", content=case["prompt"])]
    canonical = a.canonical
    initial = load(next((run.parent / "mac14b-grid-v1-20261128/episodes").glob("*/request-000.json")))
    same(initial["tools"], tools)
    seen = set()
    calls = []
    counts = Counter()
    reasoning = []
    final = None
    parsed_count = 0
    for t, (qp, rp) in enumerate(zip(requests, responses)):
        assert qp.name == f"request-{t:03}.json" and rp.name == f"response-{t:03}.json"
        req, res = load(qp), load(rp)
        same(req, dict(initial, messages=history, tools=tools))
        raw = res["__verbose"]
        assert res["system_fingerprint"] == "b11574-8bb3cf0d2" and res["model"] == raw["model"] == cfg["model"]
        rendered = template.render(messages=history, tools=tools, add_generation_prompt=True, enable_thinking=True)
        assert raw["prompt"] == rendered and raw["truncated"] is False
        assert raw["timings"] == res["timings"] and res["timings"]["cache_n"] == 0
        settings = raw["generation_settings"]
        for key, value in dict(seed=75905, temperature=0.6, top_p=0.95, top_k=20, min_p=0, max_tokens=8192,
                               presence_penalty=0, frequency_penalty=0, repeat_penalty=1).items():
            assert abs(settings[key] - value) < 1e-6, key
        assert settings["reasoning_format"] == "deepseek" and settings["chat_format"] == "peg-native"
        if res["choices"][0]["finish_reason"] == "length":
            msg = res["choices"][0]["message"]
            tokens = raw["tokens"]
            assert raw["stop_type"] == "limit" and raw["stop"] is True and tokens[0] == 151667 and 151645 not in tokens
            assert len(tokens) == cfg["max_output_tokens"] == raw["tokens_predicted"] == res["usage"]["completion_tokens"]
            assert raw["content"].startswith("<think>\n") and "</think>" not in raw["content"]
            assert raw["content"][len("<think>\n"):] == msg["reasoning_content"]
            same([a.MARKERS[x] for x in re.findall(r"</?think>|</?tool_call>", raw["content"])],
                 [x for x in tokens if x in a.MARKERS.values()])
            assert not msg.get("content") and not msg.get("tool_calls") and t + 1 == len(responses)
            assert term["status"] == "error"
            reasoning.append(dict(turn=t, state="unclosed_output_budget", after_tool=t > 0))
            break
        msg, reason, actions, unclosed = a.actual_actions(res, seen, allow_unclosed=True)
        if unclosed:
            assert term["status"] == "error" and "unclosed" in term["error"] and t + 1 == len(responses)
            reasoning.append(dict(turn=t, state="unclosed", after_tool=t > 0))
            break
        state = "closed_nonempty" if reason.strip() else "closed_empty"
        reasoning.append(dict(turn=t, state=state, after_tool=t > 0, before_action=bool(actions)))
        p = parsed[parsed_count]
        parsed_count += 1
        same(p["assistant_message"], msg)
        same(p["calls"], actions)
        same(p["reasoning_segment"], reason)
        same(p["reasoning"], msg.get("reasoning_content"))
        assert p["response_sha256"] == a.sha(rp) and p["request_sha256"] == a.sha(qp)
        assert p["turn"] == t and p["episode_id"] == case["id"]
        history.append(msg)
        if not actions:
            assert t + 1 == len(responses) and term["status"] == "completed"
            final = msg["content"]
        for i, call in enumerate(actions):
            j = len(calls)
            seen.add(call["call_id"])
            assert queued[j]["call_index"] == i
            tool = a.reconcile_execution(case, call, t, bridges[j], events[j], queued[j], frozen)
            history.append(tool)
            assert t + 1 < len(requests) or (term.get("error") == "turn budget exhausted" and len(requests) == cfg["max_turns"])
            calls.append(dict(turn=t, **call, result=a.strict(tool["content"]), delivered=t+1 < len(requests)))
            counts[call["name"]] += 1
    assert len(calls) == len(events) and parsed_count == len(parsed)
    derived = load(ep / "derived.json")
    same(final, derived["final_content"])
    same([x["name"] for x in calls], derived["executed_tools"])
    same(term["status"], derived["status"])
    try:
        obj = a.strict(final)
    except (ValueError, TypeError):
        obj = None
    result = dict(case_id=case["id"], terminal=term, actual_response_count=len(responses), reasoning=reasoning,
                  calls=calls, call_counts=dict(counts), final_content=final, recording_reconciled=True)
    if case.get("family") == "verification" and "verify/current.json" in case["resources"]["files"]:
        expected = recompute(case["resources"]["files"])
        answer = obj.get("answer") if isinstance(obj, dict) else None
        checks = answer.get("checks") if isinstance(answer, dict) else None

        def field(source, key, value):
            present = isinstance(source, dict) and key in source
            observed = dict(value=source[key]) if present else {}
            return dict(expected=value, present=present, correct=present and canonical(source[key]) == canonical(value), **observed)

        result["verification"] = dict(
            ready=field(answer, "ready", expected["ready"]), missing_fields=field(answer, "missing_fields", expected["missing_fields"]),
            checks={key: dict(**field(checks, key, value), invoked=any(x["name"]=="run_current_check"
                    and x["arguments"]=={"check_id":key} and x["result"]["status"]=="ok" for x in calls),
                    evaluable=value is not None) for key,value in expected["checks"].items()},
            exact_typed=canonical(answer)==canonical(expected),
            explanation=obj.get("explanation") if isinstance(obj,dict) else None)
    return result


def inspect(run):
    a = load_module(run.parent / "mac-native-bundles-2026-11-28/reviews/ordered_audit.py",
                    "6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3")
    config = a.load(run / "execution-identity.json")["config"]
    tpath = run / "server/selected-template.jinja"
    assert a.sha(tpath) == a.TEMPLATE
    env = jinja2.Environment()
    env.filters["tojson"] = lambda v: json.dumps(v, ensure_ascii=False, allow_nan=False)
    template = env.from_string(tpath.read_text())
    frozen = a.historical_review(run.parent)
    return [review_episode(run, case, config, template, frozen, a)
            if (run/"episodes"/case["id"]).exists() else dict(case_id=case["id"],attempted=False)
            for case in a.load(run / "schedule.json") if case.get("profile") != "native_baseline"]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(inspect(parser.parse_args().run.resolve()), indent=2))
