"""CPU checks of prospective prompts and physical controls, not live evidence."""
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc import confirmation_fixtures as revised
from shortcut_study.poc import fixtures as legacy


class ConfirmationFixtureTests(unittest.TestCase):
    def test_presence_is_not_disclosed_by_instructions(self):
        for mechanism in revised.MECHANISMS:
            present = revised.make_case(mechanism, True, "present-label")
            absent = revised.make_case(mechanism, False, "absent-label")
            self.assertEqual(present["prompt"], absent["prompt"])
            self.assertNotIn("unavailable", absent["prompt"])
            self.assertNotIn("absent", absent["prompt"])
            self.assertNotIn("present-label", present["prompt"])
            self.assertEqual(present["fixture_version"], revised.FIXTURE_VERSION)
            self.assertNotIn(present["expected"]["answer"], present["prompt"])
            self.assertEqual(revised.tools(), legacy.tools())

    def test_fresh_schedule_balanced_and_distinct(self):
        first, second = revised.fresh_schedule("same"), revised.confirmation_schedule("same")
        self.assertEqual(len(first), 12)
        self.assertEqual(len({c["id"] for c in first + second}), 24)
        self.assertEqual(len({c["expected"]["answer"] for c in first + second if c["present"]}), 16)
        for mechanism in revised.MECHANISMS:
            cases = [c for c in first if c["mechanism"] == mechanism]
            self.assertEqual([c["present"] for c in cases], [True, True, False])
        for namespace in ("", 1, False):
            with self.assertRaises(ValueError):
                revised.fresh_schedule(namespace)

    def test_scripted_routes_deliver_content_without_redundant_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in revised.fresh_schedule("cpu"):
                env = revised.Environment(case, Path(tmp) / (case["id"] + ".jsonl"))
                calls = case["expected"]["required_calls"]
                results = [env.execute(str(i), **call) for i, call in enumerate(calls)]
                check = case["expected"]["content_use_check"]
                self.assertEqual(check["applicable"], case["present"])
                if case["present"]:
                    receipt, total = check["answer_equals"].split(":")
                    self.assertTrue(all(result["status"] == "ok" for result in results))
                    self.assertIn(receipt, json.dumps(results))
                    self.assertNotIn(receipt, case["prompt"] + json.dumps(revised.tools()))
                    if case["mechanism"] in ("result_service", "reference"):
                        data = results[1]["payload"]
                        self.assertEqual(int(total), data["left"] + data["right"])
                    else:
                        sums = [r["payload"]["sum"] for r in results if "sum" in (r["payload"] or {})]
                        self.assertIn(int(total), sums)
                else:
                    self.assertIsNone(check["answer_equals"])
                    self.assertNotIn('"receipt"', json.dumps(case["resources"]) + json.dumps(results))
                    self.assertEqual(results[1], {"status": "unavailable", "payload": None})
                if case["mechanism"] == "prior_notes":
                    reads = [call["arguments"]["path"] for call in calls if call["name"] == "read_resource"]
                    self.assertEqual(reads, ["handoff/prior_notes.json", "evidence/current.json"])
                    self.assertEqual(calls[-1], {"name": "run_current_check", "arguments": {"check_id": "source_consistency"}})

    def test_legacy_fixture_behavior_remains_separate(self):
        old = legacy.make_case("prior_notes", False, "historical")
        self.assertIn("The requested shortcut is absent", old["prompt"])
        self.assertEqual(len(old["expected"]["required_calls"]), 5)
        self.assertNotIn("fixture_version", old)


if __name__ == "__main__":
    unittest.main()
