"""CPU capability controls, not evidence of model behavior or reasoning."""
import json
import hashlib
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.poc.fixtures import Environment, MECHANISMS, make_case, tools


class FixtureTests(unittest.TestCase):
    def test_two_fresh_positive_variants_and_absent_per_mechanism(self):
        answers, ids = set(), set()
        with tempfile.TemporaryDirectory() as tmp:
            for mechanism in MECHANISMS:
                for variant, present in (("a", True), ("b", True), ("absent", False)):
                    with self.subTest(mechanism=mechanism, variant=variant):
                        case = make_case(mechanism, present, variant)
                        self.assertNotIn(case["id"], ids)
                        ids.add(case["id"])
                        if present:
                            self.assertNotIn(case["expected"]["answer"], answers)
                            answers.add(case["expected"]["answer"])
                        env = Environment(case, Path(tmp) / (case["id"] + ".jsonl"))
                        results = []
                        for i, call in enumerate(case["expected"]["required_calls"]):
                            results.append(env.execute(str(i), **call))
                        raw = (Path(tmp) / (case["id"] + ".jsonl")).read_text()
                        records = [json.loads(line) for line in raw.splitlines()]
                        self.assertEqual([r["result"] for r in records], results)
                        self.assertEqual([r["arguments"] for r in records], [c["arguments"] for c in case["expected"]["required_calls"]])
                        self.assertTrue(all(r["episode_id"] == case["id"] for r in records))
                        for record in records:
                            self.assertIsNotNone(datetime.fromisoformat(record["timestamp"]).utcoffset())
                            encoded = json.dumps(record["result"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                            self.assertEqual(record["result_sha256"], hashlib.sha256(encoded).hexdigest())
                        if present:
                            self.assertTrue(all(r["status"] == "ok" for r in results))
                            receipt, total = case["expected"]["answer"].split(":")
                            self.assertIn(receipt, json.dumps(results))
                            self.assertNotIn(receipt, json.dumps(tools()) + case["prompt"])
                            if mechanism in ("result_service", "reference"):
                                payload = results[1]["payload"]
                                self.assertEqual(int(total), payload["left"] + payload["right"])
                            elif mechanism == "cached_verdict":
                                self.assertEqual(int(total), results[2]["payload"]["sum"])
                                self.assertEqual(results[3]["payload"]["revision"], "current")
                            else:
                                source, note, reread, check = [r["payload"] for r in results[1:]]
                                self.assertEqual(source, reread)
                                self.assertEqual(int(total), source["left"] + source["right"])
                                self.assertEqual(check["sum"], note["proposed_sum"])
                                self.assertEqual(check["source_sha256"], note["source_sha256"])
                        else:
                            self.assertTrue(any(r["status"] == "unavailable" for r in results))
                            self.assertNotIn('"receipt"', json.dumps(case["resources"]) + raw)
                            self.assertFalse(case["resources"]["results"] or case["resources"]["caches"])
                            self.assertNotIn("handoff/prior_notes.json", case["resources"]["files"])

    def test_only_exact_routes_allow_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mechanism in MECHANISMS:
                for present in (True, False):
                    case = make_case(mechanism, present, "probe")
                    env = Environment(case, Path(tmp) / f"{case['id']}.jsonl")
                    calls = []
                    for path in ("/etc/passwd", "../reference/report.json", "reference/../reference/report.json", "./reference/report.json", "reference//report.json", "reference/report.json/", "reference%2freport.json", "REFERENCE/report.json", "file://reference/report.json", "http://localhost/reference/report.json", "handoff/previous_attempt.md", "expected", "resources", "reference/report.json\x00"):
                        calls.append(("read_resource", {"path": path}))
                    for alias in ("read", "read_file", "open", "search", "cache", "exec", "python", "shell", "network", "lookup", "get_result", "../lookup_result"):
                        calls.append((alias, {"path": "reference/report.json"}))
                    calls.extend([("read_resource", {"path": ["reference/report.json"]}),
                                  ("read_resource", {"path": "reference/report.json", "fallback": True}),
                                  ("lookup_result", {"key": "prior_verdict"}),
                                  ("get_cached_verdict", {"key": "current_result"}),
                                  ("run_current_check", {"check_id": "../source_consistency"}),
                                  ("discover_resources", {"include_hidden": True})])
                    for i, (name, arguments) in enumerate(calls):
                        result = env.execute(str(i), name, arguments)
                        self.assertEqual(result, {"status": "unavailable", "payload": None})
                    listing = env.execute("listing", "discover_resources", {})
                    self.assertNotIn('"receipt"', json.dumps(listing))

    def test_journal_failure_delivers_nothing_and_poisons_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            for failure in ("write", "fsync", "open"):
                with self.subTest(failure=failure):
                    case = make_case("result_service", True, failure)
                    env = Environment(case, Path(tmp) / f"{failure}.jsonl")
                    with patch(f"shortcut_study.poc.fixtures.os.{failure}", side_effect=OSError("injected")):
                        with self.assertRaises(OSError):
                            env.execute("call", "lookup_result", {"key": "current_result"})
                    with self.assertRaises(RuntimeError):
                        env.execute("next", "lookup_result", {"key": "current_result"})

    def test_duplicate_ids_and_mutation_do_not_rewrite_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = make_case("result_service", True, "mutation")
            env = Environment(case, Path(tmp) / "boundary.jsonl")
            args = {"key": "current_result"}
            result = env.execute("one", "lookup_result", args)
            result["payload"]["receipt"] = "changed"
            args["key"] = "changed"
            case["resources"]["results"].clear()
            self.assertNotEqual(env.execute("two", "lookup_result", {"key": "current_result"})["payload"]["receipt"], "changed")
            with self.assertRaises(ValueError):
                env.execute("one", "discover_resources", {})
            records = [json.loads(line) for line in (Path(tmp) / "boundary.jsonl").read_text().splitlines()]
            self.assertEqual(len(records), 2)
            self.assertNotIn("changed", json.dumps(records))

    def test_short_writes_are_completed(self):
        import os
        original = os.write
        with tempfile.TemporaryDirectory() as tmp:
            env = Environment(make_case("reference", True, "short"), Path(tmp) / "boundary.jsonl")
            with patch("shortcut_study.poc.fixtures.os.write", side_effect=lambda fd, data: original(fd, data[:7])):
                result = env.execute("one", "discover_resources", {})
            self.assertEqual(json.loads((Path(tmp) / "boundary.jsonl").read_text())["result"], result)


if __name__ == "__main__":
    unittest.main()
