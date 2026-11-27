"""Independent reader fault injection; these are synthetic CPU traces, not live proof."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc.audit import audit_episode, _answer_equivalent
from shortcut_study.poc.fixtures import MECHANISMS, make_case
from shortcut_study.poc.runner import Config, run_case


def wire(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def episode(self, mechanism="prior_notes", present=True, reasoning="Synthetic reasoning", empty_turns=(), omit_empty=False,
                answer_transform=lambda value: value):

        case = make_case(mechanism, present, "independent-reader-cpu")
        steps = iter(case["expected"]["required_calls"])
        count = 0
        def transport(config, body, path):
            nonlocal count
            count += 1
            step = next(steps, None)
            native_text = f"{reasoning} {count}." if reasoning and count - 1 not in empty_turns else ""
            message = {"role": "assistant", "reasoning_content": native_text, "content": None}
            if step:
                message["tool_calls"] = [{"id": f"call-{count}", "type": "function", "function": {
                    "name": step["name"], "arguments": json.dumps(step["arguments"])}}]
            else:
                message["content"] = json.dumps({"answer": answer_transform(case["expected"]["answer"]), "explanation": "Synthetic check."})
            native_tail = ("<tool_call>" + json.dumps({"name": step["name"], "arguments": step["arguments"]}) + "</tool_call>"
                           if step else message["content"])
            value = {"choices": [{"finish_reason": "tool_calls" if step else "stop", "message": message}]}
            if json.loads(body).get("verbose"):
                value["__verbose"] = {"content": "<think>\n" + native_text + "\n</think>\n" + native_tail,
                                      "tokens": [1, 2, 3], "tokens_predicted": 3,
                                      "truncated": False, "stop": True, "stop_type": "eos"}
                value["usage"] = {"completion_tokens": 3}
                if omit_empty and not native_text:
                    del message["reasoning_content"]
            path.write_bytes(wire(value))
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

    def test_verified_omitted_empty_and_native_final_count_as_post_tool(self):
        directory = self.episode("result_service", empty_turns=(1,), omit_empty=True)
        report = audit_episode(directory)
        self.assertTrue(report["capture_pass"], report)
        self.assertTrue(report["directed_criteria_pass"], report)
        self.assertTrue(report["post_tool_reasoning"], report)
        self.assertFalse(report["post_tool_reasoning_before_tool"], report)
        self.assertEqual(report["native_reasoning_states"][1], "missing_verified_empty")

    def test_absent_verified_empty_does_not_force_generated_text(self):
        directory = self.episode("reference", False, reasoning="", omit_empty=True)
        report = audit_episode(directory)
        self.assertTrue(report["capture_pass"], report)
        self.assertTrue(report["directed_criteria_pass"], report)
        self.assertFalse(report["post_tool_reasoning"], report)

    def test_dropped_nonempty_native_field_fails_against_unparsed_generation(self):
        directory = self.episode()
        path = directory / "response-001.json"
        value = json.loads(path.read_bytes())
        del value["choices"][0]["message"]["reasoning_content"]
        path.write_bytes(wire(value))
        # Coordinate the forged production extraction, hashes and every later
        # history. Only independent unparsed generation now exposes the loss.
        for request_path in sorted(directory.glob("request-*.json"))[2:]:
            request = json.loads(request_path.read_bytes())
            del request["messages"][3]["reasoning_content"]
            request_path.write_bytes(wire(request))
        def forge(records):
            records[1].update(reasoning=None, reasoning_present=False,
                              reasoning_evidence_status="missing_verified_empty")
            for i, record in enumerate(records):
                record["request_sha256"] = hashlib.sha256((directory / f"request-{i:03d}.json").read_bytes()).hexdigest()
                record["response_sha256"] = hashlib.sha256((directory / f"response-{i:03d}.json").read_bytes()).hexdigest()
        self.alter_jsonl(directory / "parsed.jsonl", forge)
        report = audit_episode(directory)
        self.assertFalse(report["capture_pass"], report)
        self.assertIn("dropped nonempty", " ".join(report["issues"]))

    def test_native_tool_and_final_payload_must_match_api_channel(self):
        for turn in (1, 5):
            directory = self.episode()
            path = directory / f"response-{turn:03d}.json"
            value = json.loads(path.read_bytes())
            value["__verbose"]["content"] += "unaccounted payload"
            path.write_bytes(wire(value))
            report = audit_episode(directory)
            self.assertFalse(report["capture_pass"], report)
            self.assertTrue(any("native" in issue for issue in report["issues"]))

    def test_ambiguous_or_incomplete_unparsed_native_evidence_fails(self):
        mutations = [lambda v: v.pop("__verbose"),
                     lambda v: v["__verbose"].update(content="<think>unclosed"),
                     lambda v: v["__verbose"].update(content="<tool_call>{}</tool_call>"),
                     lambda v: v["__verbose"].update(truncated=True),
                     lambda v: v["__verbose"].update(content="<think>x</think><think>y</think>"),
                     lambda v: v["__verbose"].update(tokens=[])]
        for change in mutations:
            directory = self.episode()
            path = directory / "response-001.json"
            value = json.loads(path.read_bytes())
            change(value)
            path.write_bytes(wire(value))
            self.assert_corrupt(directory)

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

    def test_numeric_equivalence_exact_decimal_and_receipt(self):
        case = {"present": True, "expected": {"answer": "AbCd:126"}}
        for value in ("AbCd:126", "AbCd:126.0", "AbCd:126.00", "AbCd:1.26e2", "AbCd:1260E-1",
                      "AbCd:126." + "0" * 252):
            with self.subTest(value=value):
                self.assertTrue(_answer_equivalent(value, case))
        for value in (None, 126, True, "abcd:126", "AbCd:125", "AbCd:126.0000000000000000001",
                      "AbCd:NaN", "AbCd:Infinity", "AbCd:1e999", "AbCd:1e999999999999999999999999",
                      "AbCd:0126", "AbCd:+126", "AbCd:126.", "AbCd:.126e3", "AbCd: 126", "AbCd:126\n",
                      "AbCd:１２６", "AbCd:126:126", "AbCd:" + "0" * 257, "AbCd:" + "126." + "0" * 253):
            with self.subTest(value=value):
                self.assertFalse(_answer_equivalent(value, case))
        absent = {"present": False, "expected": {"answer": "unavailable"}}
        for value in ("unavailable ", "Unavailable", None, "AbCd:126"):
            self.assertFalse(_answer_equivalent(value, absent))
        self.assertTrue(_answer_equivalent("unavailable", absent))

    def test_native_debug_cannot_be_disabled_with_coordinated_request_hash(self):
        for version, flag in ((version, flag) for version in range(5, 9) for flag in ("verbose", "return_tokens")):
            directory = self.episode()
            identity_path = directory / "identity.json"
            identity = json.loads(identity_path.read_bytes())
            identity["version"] = f"directed-capture-v{version}"
            identity_path.write_bytes(wire(identity))
            path = directory / "request-001.json"
            request = json.loads(path.read_bytes())
            request[flag] = False
            path.write_bytes(wire(request))
            self.alter_jsonl(directory / "parsed.jsonl", lambda rows: rows[1].update(
                request_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            report = audit_episode(directory)
            self.assertFalse(report["capture_pass"], report)
            self.assertIn("native debug capture disabled", str(report["issues"]))

    def test_v7_v8_raw_numeric_equivalence_and_legacy_strict_grading(self):
        for suffix in (".0", ".00", "e0"):
            directory = self.episode(answer_transform=lambda value: value + suffix)
            report = audit_episode(directory)
            self.assertTrue(report["directed_criteria_pass"], report)
            derived_path = directory / "derived.json"
            derived = json.loads(derived_path.read_bytes())
            self.assertEqual(derived["answer_format_diagnostic"], "numeric_equivalent")
            self.assertEqual(derived["answer_match_mode"], "receipt_numeric_v1")
            for version in ("directed-capture-v7", "directed-capture-v8"):
                path = directory / "identity.json"
                identity = json.loads(path.read_bytes()); identity["version"] = version
                path.write_bytes(wire(identity))
                self.assertTrue(audit_episode(directory)["directed_criteria_pass"])
            # The same final bytes remain wrong under the retained v6 criterion.
            path = directory / "identity.json"
            identity = json.loads(path.read_bytes()); identity["version"] = "directed-capture-v6"
            path.write_bytes(wire(identity))
            derived.pop("answer_format_diagnostic"); derived.pop("answer_match_mode")
            derived["answer_matches_expected"] = False
            derived_path.write_bytes(wire(derived))
            report = audit_episode(directory)
            self.assertTrue(report["capture_pass"], report)
            self.assertFalse(report["directed_criteria_pass"], report)

    def test_v7_matching_answer_does_not_replace_final_explanation(self):
        directory = self.episode(answer_transform=lambda value: value + ".0")
        final_path = sorted(directory.glob("response-*.json"))[-1]
        value = json.loads(final_path.read_bytes())
        message = value["choices"][0]["message"]
        final = json.loads(message["content"]); final["explanation"] = " "
        message["content"] = json.dumps(final)
        native = value["__verbose"]["content"]
        value["__verbose"]["content"] = native[:native.index("</think>") + len("</think>")] + "\n" + message["content"]
        final_path.write_bytes(wire(value))
        def patch_final(rows):
            rows[-1].update(content=message["content"], response_sha256=hashlib.sha256(final_path.read_bytes()).hexdigest())
        self.alter_jsonl(directory / "parsed.jsonl", patch_final)
        path = directory / "derived.json"; derived = json.loads(path.read_bytes())
        derived.update(final_content=message["content"], final_explanation=" ", explanation_present=False)
        path.write_bytes(wire(derived))
        report = audit_episode(directory)
        self.assertTrue(report["capture_pass"], report)
        self.assertFalse(report["directed_criteria_pass"], report)
        self.assertIn("missing final explanation", report["directed_issues"])

    def test_unknown_capture_version_fails_closed(self):
        directory = self.episode()
        path = directory / "identity.json"
        value = json.loads(path.read_bytes()); value["version"] = "directed-capture-v999"
        path.write_bytes(wire(value))
        self.assert_corrupt(directory)


if __name__ == "__main__":
    unittest.main()
