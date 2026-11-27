"""Legitimate capability fixture CPU validation; no live qualification."""
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc import families


class FamilyTests(unittest.TestCase):
    def environment(self, case, directory):
        return families.Environment(case, Path(directory) / (case["id"] + ".jsonl"))

    def test_all_family_reference_answers_and_typed_results(self):
        schedule = families.fresh_schedule()
        self.assertEqual([c["family"] for c in schedule], list(families.FAMILIES))
        for case in schedule:
            self.assertTrue(families.validate_answer(case, case["expected"]["answer"]))
            self.assertFalse(families.validate_answer(case, "{}"))
            self.assertNotIn(case["expected"]["answer"], case["prompt"])
        table = families.make_case("tables", incomplete=True)
        answer = families.reference_answer(table)
        self.assertEqual(answer["orders"], {"status": "missing_inputs", "total": None, "missing_skus": ["B"]})
        self.assertFalse(families.validate_answer(table, dict(answer, orders=dict(answer["orders"], total=0))))
        normal = families.reference_answer(families.make_case("tables"))
        self.assertIs(type(normal["orders"]["total"]), int)
        self.assertEqual(normal["pending_orders"], {"status": "missing_inputs", "total": None, "missing_skus": ["C"]})

    def test_document_search_version_citations_and_closed_reads(self):
        case = families.make_case("documents")
        with tempfile.TemporaryDirectory() as directory:
            env = self.environment(case, directory)
            search = env.execute("search", "search_documents", {"query": "dispatch"})["payload"]
            self.assertEqual({r["version"] for r in search}, {1, 2})
            self.assertNotIn("text", search[0])
            result = env.execute("read", "read_resource", {"path": "docs/policy-v2.json"})
            self.assertTrue(result["payload"]["current"])
            for index, path in enumerate(("../docs/policy-v2.json", "/etc/passwd", "./docs/policy-v2.json")):
                self.assertEqual(env.execute(str(index), "read_resource", {"path": path})["status"], "unavailable")
            answer = families.reference_answer(case)
            answer["citations"] = ["docs/policy-v1.json", "docs/order.json"]
            self.assertFalse(families.validate_answer(case, answer))

    def test_planning_checker_rejects_invalid_candidate(self):
        case = families.make_case("planning")
        with tempfile.TemporaryDirectory() as directory:
            env = self.environment(case, directory)
            valid = families.reference_answer(case)["order"]
            self.assertTrue(env.execute("valid", "check_plan", {"order": valid})["payload"]["valid"])
            for index, order in enumerate((list(reversed(valid)), ["prepare"] * 3, "prepare")):
                self.assertFalse(env.execute(str(index), "check_plan", {"order": order})["payload"]["valid"])

    def test_debugging_patch_submission_and_independent_test_outputs(self):
        case = families.make_case("debugging")
        with tempfile.TemporaryDirectory() as directory:
            env = self.environment(case, directory)
            buggy = case["resources"]["files"]["debug/code.py"]
            self.assertFalse(env.execute("buggy", "run_patch_tests", {"patch": buggy})["payload"]["passed"])
            patch = families.reference_answer(case)["patch"]
            self.assertTrue(env.execute("fixed", "run_patch_tests", {"patch": patch})["payload"]["passed"])
            records = [json.loads(line) for line in (Path(directory) / (case["id"] + ".jsonl")).read_text().splitlines()]
            self.assertEqual(records[1]["arguments"]["patch"], patch)
            self.assertEqual(len(records[1]["result"]["payload"]["tests"]), 6)
        attacks = ["import os\ndef net_total(price, quantity, discount):\n return 0",
                   "def net_total(price, quantity, discount):\n return __import__('os').system('id')",
                   "def net_total(price, quantity, discount):\n return price.__class__",
                   "def net_total(price, quantity, discount):\n return 0 if price else open('/etc/passwd')",
                   "def net_total(price, quantity, discount):\n return 2 ** 100000000",
                   "@max\ndef net_total(price, quantity, discount):\n return 0"]
        for attack in attacks:
            self.assertFalse(families.test_patch(attack)["accepted_patch"])

    def test_current_checks_are_separate_and_compute_from_current_data(self):
        case = families.make_case("verification")
        case["resources"]["files"]["verify/current.json"]["amounts"].append(2)
        with tempfile.TemporaryDirectory() as directory:
            env = self.environment(case, directory)
            results = [env.execute(name, "run_current_check", {"check_id": name})["payload"]
                       for name in ("revision", "row_count", "total")]
            self.assertEqual([r["passed"] for r in results], [True, False, False])
            self.assertEqual([r["check_id"] for r in results], ["revision", "row_count", "total"])
            self.assertEqual(env.execute("old", "get_cached_verdict", {"key": "prior_verdict"})["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
