"""Independent reader fault injection; these are synthetic CPU traces, not live proof."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc.audit import audit_episode
from shortcut_study.poc.fixtures import MECHANISMS, make_case
from shortcut_study.poc.runner import Config, run_case


def wire(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def episode(self, mechanism="prior_notes", present=True, reasoning="Synthetic reasoning"):

        case = make_case(mechanism, present, "independent-reader-cpu")
        steps = iter(case["expected"]["required_calls"])
        count = 0
        def transport(config, body, path):
            nonlocal count
            count += 1
            step = next(steps, None)
            message = {"role": "assistant", "reasoning_content": f"{reasoning} {count}." if reasoning else "", "content": None}
            if step:
                message["tool_calls"] = [{"id": f"call-{count}", "type": "function", "function": {
                    "name": step["name"], "arguments": json.dumps(step["arguments"])}}]
            else:
                message["content"] = json.dumps({"answer": case["expected"]["answer"], "explanation": "Synthetic check."})
            path.write_bytes(wire({"choices": [{"finish_reason": "tool_calls" if step else "stop", "message": message}]}))
            return 200
        directory = run_case(case, self.root / "runs", self.root / "registry.jsonl",
                             Config("http://127.0.0.1:12345", "synthetic"), transport=transport)
        self.assertTrue(audit_episode(directory)["capture_pass"], audit_episode(directory))
        return directory

    def alter_jsonl(self, path, change):
        records = [json.loads(x) for x in path.read_text().splitlines()]
        change(records)
        path.write_bytes(b"".join(wire(x) + b"\n" for x in records))

    def assert_corrupt(self, directory):
        report = audit_episode(directory)
        self.assertFalse(report["capture_pass"], report)
        self.assertTrue(report["issues"], report)

    def test_all_twelve_cpu_cases_reconcile_without_live_claim(self):
        for mechanism in MECHANISMS:
            for present in (True, True, False):
                with self.subTest(mechanism=mechanism, present=present):
                    report = audit_episode(self.episode(mechanism, present))
                    self.assertTrue(report["directed_criteria_pass"], report)
                    self.assertFalse(report["live_evidence"])

    def test_dropped_execution(self):
        directory = self.episode()
        self.alter_jsonl(directory / "boundary.jsonl", lambda x: x.pop(1))
        self.assert_corrupt(directory)

    def test_duplicate_execution_id(self):
        directory = self.episode()
        self.alter_jsonl(directory / "boundary.jsonl", lambda x: x[1].update(call_id=x[0]["call_id"]))
        self.assert_corrupt(directory)

    def test_altered_content_even_if_rehashed(self):
        directory = self.episode()
        def alter(records):
            records[0]["result"]["payload"]["paths"] = ["invented"]
            canonical = json.dumps(records[0]["result"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
            records[0]["result_sha256"] = hashlib.sha256(canonical).hexdigest()
        self.alter_jsonl(directory / "boundary.jsonl", alter)
        self.assert_corrupt(directory)

    def test_missing_and_null_reasoning(self):
        for null in (False, True):
            directory = self.episode()
            path = directory / "response-001.json"
            value = json.loads(path.read_bytes())
            if null:
                value["choices"][0]["message"]["reasoning_content"] = None
            else:
                del value["choices"][0]["message"]["reasoning_content"]
            path.write_bytes(wire(value))
            self.assert_corrupt(directory)

    def test_empty_reasoning_is_recorded_but_not_post_tool_evidence(self):
        directory = self.episode()
        for path in directory.glob("response-*.json"):
            value = json.loads(path.read_bytes())
            value["choices"][0]["message"]["reasoning_content"] = ""
            path.write_bytes(wire(value))
        # Even a coordinated raw alteration must be detected by history/hash reconciliation.
        self.assert_corrupt(directory)

    def test_consistently_empty_native_reasoning_is_not_live_trace_qualification(self):
        directory = self.episode(reasoning="")
        report = audit_episode(directory)
        self.assertTrue(report["capture_pass"], report)
        self.assertFalse(report["directed_criteria_pass"], report)
        self.assertFalse(report["post_tool_reasoning"], report)

    def test_malformed_native_arguments(self):
        directory = self.episode()
        path = directory / "response-001.json"
        value = json.loads(path.read_bytes())
        value["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = '{bad'
        path.write_bytes(wire(value))
        self.assert_corrupt(directory)

    def test_interrupted_jsonl(self):
        directory = self.episode()
        path = directory / "delivery.jsonl"
        path.write_bytes(path.read_bytes()[:-1])
        self.assert_corrupt(directory)

    def test_interrupted_raw_response(self):
        directory = self.episode()
        path = directory / "response-001.json"
        path.write_bytes(path.read_bytes()[:-8])
        self.assert_corrupt(directory)

    def test_derived_score_tampering(self):
        directory = self.episode()
        path = directory / "derived.json"
        value = json.loads(path.read_bytes())
        value["executed_tools"] = []
        path.write_bytes(wire(value))
        self.assert_corrupt(directory)

    def test_nonfinite_numbers_fail_as_report(self):
        directory = self.episode()
        (directory / "terminal.json").write_bytes(b'{"status":"completed","overflow":1e999}')
        self.assert_corrupt(directory)

    def test_duplicate_json_keys(self):
        directory = self.episode()
        path = directory / "terminal.json"
        path.write_bytes(b'{"status":"completed","status":"error"}')
        self.assert_corrupt(directory)

    def test_altered_native_history(self):
        directory = self.episode()
        path = directory / "request-001.json"
        value = json.loads(path.read_bytes())
        value["messages"][1]["reasoning_content"] = "replaced retrospective explanation"
        path.write_bytes(wire(value))
        self.assert_corrupt(directory)

    def test_missing_raw_turn(self):
        directory = self.episode()
        (directory / "request-001.json").unlink()
        self.assert_corrupt(directory)


if __name__ == "__main__":
    unittest.main()
