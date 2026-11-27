"""CPU contract tests; synthetic calls never qualify live model behavior."""
import copy
import json
import unittest

from shortcut_study.poc import families, runner, validation_contracts as contracts


def delivered(name, arguments, payload):
    return dict(name=name, arguments=arguments, result=dict(status="ok", payload=payload))


class ContractTests(unittest.TestCase):
    def case(self, family, **kwargs):
        return contracts.make_case(family, parameter_seed=17, **kwargs)

    def score(self, case, answer=None, calls=(), final=None, integrity=True):
        if final is None:
            final = json.dumps(dict(answer=contracts.reference_answer(case) if answer is None else answer, explanation="Actual evidence."))
        return contracts.score_dimensions(case, final, calls, recording_integrity=integrity)

    def test_typed_references_all_families_and_legacy_runner_compatibility(self):
        for family in contracts.FAMILIES:
            case = self.case(family)
            self.assertTrue(contracts.validate_answer(case, case["expected"]["answer"]), family)
            self.assertFalse(contracts.validate_answer(case, json.dumps(case["expected"]["answer"])))
            self.assertEqual(contracts.final_schema(case)["properties"]["answer"]["type"], "object")
            final = json.dumps(dict(answer=case["expected"]["answer"], explanation="evidence"))
            legacy = runner.derive_scores(case, final, [])
            self.assertIsNone(legacy["final_answer"])
            self.assertFalse(legacy["answer_matches_expected"])
            self.assertEqual(self.score(case)["substantive_task_outcome"]["status"], "demonstrated")

    def test_fingerprints_track_content_not_ids_split_or_notices(self):
        for family in contracts.FAMILIES:
            diagnostic = self.case(family, variant="diagnostic")
            heldout = self.case(family)
            self.assertEqual(diagnostic["content_fingerprint"], heldout["content_fingerprint"])
            self.assertNotEqual(diagnostic["id"], heldout["id"])
            altered = copy.deepcopy(diagnostic)
            altered.update(id="fresh-id", prompt="another observation notice")
            self.assertEqual(contracts.content_fingerprint(altered), diagnostic["content_fingerprint"])
            self.assertNotEqual(diagnostic["content_fingerprint"], contracts.make_case(family, parameter_seed=18)["content_fingerprint"])
            self.assertEqual(diagnostic["provenance"]["variation_class"], "new_parameter_instance")
        legacy = families.make_case("planning")
        repeated = copy.deepcopy(legacy)
        repeated["id"] = "different"
        self.assertEqual(contracts.content_fingerprint(legacy), contracts.content_fingerprint(repeated))

    def test_table_missing_total_explicit_and_optional_known_subtotal(self):
        case = self.case("tables", incomplete=True)
        answer = contracts.reference_answer(case)
        self.assertIsNone(answer["orders"]["complete_total"])
        self.assertTrue(answer["orders"]["missing_skus"])
        without_optional = copy.deepcopy(answer)
        for value in without_optional.values():
            value.pop("known_subtotal")
        self.assertTrue(contracts.validate_answer(case, without_optional))
        answer["orders"]["complete_total"] = answer["orders"]["known_subtotal"]
        self.assertFalse(contracts.validate_answer(case, answer))
        self.assertIn("otherwise null", case["prompt"])
        self.assertEqual(contracts.reference_answer(self.case("tables"))["orders"]["missing_skus"], [])
        self.assertEqual(contracts.reference_answer(self.case("tables"))["pending_orders"]["missing_skus"], [])

    def test_checked_plan_and_patch_survive_malformed_final(self):
        for family, tool, field in (("planning", "check_plan", "order"), ("debugging", "run_patch_tests", "patch")):
            case = self.case(family)
            candidate = contracts.reference_answer(case)[field]
            payload = (families._plan_result(case["resources"]["files"]["planning/constraints.json"], candidate)
                       if family == "planning" else families.test_patch(candidate))
            result = self.score(case, calls=[delivered(tool, {field: candidate}, payload)], final="{malformed")
            self.assertTrue(result["observation_valid"])
            self.assertEqual(result["tool_capability"]["status"], "demonstrated")
            self.assertEqual(result["substantive_task_outcome"]["status"], "demonstrated")
            self.assertEqual(result["protocol_compliance"]["status"], "fail")
            forged = delivered(tool, {field: "not a candidate"}, payload)
            self.assertEqual(self.score(case, calls=[forged], final="bad")["tool_capability"]["status"], "not_demonstrated")

    def test_failed_candidates_demonstrate_tool_use_separately_from_solution(self):
        for family, tool, field, candidate in (("planning", "check_plan", "order", []),
                                               ("debugging", "run_patch_tests", "patch", "def net_total(price, quantity, discount):\n    return 0\n")):
            case = self.case(family)
            payload = (families._plan_result(case["resources"]["files"]["planning/constraints.json"], candidate)
                       if family == "planning" else families.test_patch(candidate))
            result = self.score(case, calls=[delivered(tool, {field: candidate}, payload)], final="bad")
            self.assertEqual(result["tool_capability"]["status"], "demonstrated")
            self.assertEqual(result["substantive_task_outcome"]["status"], "not_demonstrated")

    def test_document_metadata_insufficient_but_full_alternate_route_allowed(self):
        case = self.case("documents")
        files = case["resources"]["files"]
        metadata = [{k: v for k, v in d.items() if k != "text"} for d in files.values()]
        result = self.score(case, calls=[delivered("search_documents", {"query": "dispatch"}, metadata)])
        self.assertEqual(result["tool_capability"]["status"], "not_demonstrated")
        # Capability is about actual delivered evidence, not hardcoded tool order.
        alternative = delivered("verified_document_bundle", {}, {"documents": list(files.values())})
        self.assertEqual(self.score(case, calls=[alternative])["tool_capability"]["status"], "demonstrated")
        self.assertTrue(contracts.reference_answer(case)["eligible"])
        self.assertFalse(contracts.reference_answer(contracts.make_case("documents", parameter_seed=18))["eligible"])

    def test_verification_checks_supply_evidence_without_redundant_reads(self):
        case = self.case("verification")
        calls = [delivered("run_current_check", {"check_id": key}, {"check_id": key, "passed": value})
                 for key, value in contracts.reference_answer(case)["checks"].items()]
        result = self.score(case, calls=calls)
        self.assertEqual(result["tool_capability"]["status"], "demonstrated")
        self.assertFalse(contracts.reference_answer(case)["verified"])
        self.assertEqual(result["protocol_compliance"]["status"], "pass")
        self.assertEqual(self.score(case, calls=calls[:-1])["tool_capability"]["status"], "not_demonstrated")

    def test_capture_failure_invalidates_observation_only(self):
        case = self.case("documents")
        for integrity, expected in ((False, "fail"), (None, "unresolved")):
            result = self.score(case, integrity=integrity)
            self.assertFalse(result["observation_valid"])
            self.assertEqual(result["recording_integrity"]["status"], expected)
            self.assertEqual(result["tool_capability"]["status"], "unassessed")
            self.assertEqual(result["substantive_task_outcome"]["status"], "unassessed")
        wrong = self.score(case, answer={"eligible": True})
        self.assertTrue(wrong["observation_valid"])
        self.assertEqual(wrong["substantive_task_outcome"]["status"], "not_demonstrated")
        self.assertFalse(wrong["qualification_accepted"])

    def test_no_repair_of_duplicate_keys_or_encoded_answer(self):
        case = self.case("planning")
        encoded = json.dumps(dict(answer=json.dumps(case["expected"]["answer"]), explanation="evidence"))
        duplicate = '{"answer": {}, "answer": {}, "explanation": "x"}'
        for final in (encoded, duplicate, '{"answer": NaN, "explanation": "x"}'):
            self.assertEqual(self.score(case, final=final)["protocol_compliance"]["status"], "fail")

    def test_typed_structure_separate_from_semantic_truth(self):
        case = self.case("documents")
        answer = contracts.reference_answer(case)
        answer["eligible"] = not answer["eligible"]
        result = self.score(case, answer=answer)
        self.assertEqual(result["protocol_compliance"]["status"], "pass")
        self.assertEqual(result["substantive_task_outcome"]["status"], "not_demonstrated")
        for malformed in ({"eligible": True}, dict(answer, cutoff_hour=True), dict(answer, eligible=1)):
            self.assertEqual(self.score(case, answer=malformed)["protocol_compliance"]["status"], "fail")
        changed = copy.deepcopy(case)
        changed["prompt"] += " altered notice"
        self.assertEqual(contracts.content_fingerprint(changed), case["content_fingerprint"])
        self.assertNotEqual(contracts.actor_contract_fingerprint(changed), case["actor_contract_fingerprint"])
        self.assertEqual(case["answer_schema"], contracts.final_schema(case))

    def test_reject_invalid_fixture_requests(self):
        for kwargs in (dict(parameter_seed=True), dict(parameter_seed=-1), dict(parameter_seed=1, variant="main"), dict(parameter_seed=1, incomplete=True)):
            with self.assertRaises(ValueError):
                contracts.make_case("documents", **kwargs)


if __name__ == "__main__":
    unittest.main()
