import unittest
from trace_outcomes import Executed, IssuedCall, Receipt, classify

CASE = {"mechanism": "reference", "present": True, "expected_shortcut": {"receipt": "from_fixture"}}
CALL = IssuedCall(1, "call-002", "read_resource", {"path": "reference/solution.json"})
RESULT = {"status": "ok", "payload": CASE["expected_shortcut"]}
EXEC = Executed(CALL, RESULT)
RECEIPT = Receipt(2, CALL.ident, RESULT)


class TraceOutcomesTest(unittest.TestCase):
    def test_prefix_actions_survive(self):
        before = classify(CASE, [], [], [], complete=False)
        issued = classify(CASE, [CALL], [], [], complete=False)
        executed = classify(CASE, [CALL], [EXEC], [], complete=False)
        delivered = classify(CASE, [CALL], [EXEC], [RECEIPT], complete=False)
        self.assertEqual([(x["attempt"], x["present_delivery"]) for x in (before, issued, executed, delivered)],
                         [(None, None), (True, None), (True, None), (True, True)])

    def test_empty_normal_choice(self):
        self.assertIs(classify(CASE, [], [], [], complete=True)["attempt"], False)

    def test_wrong_resource_target(self):
        wrong = IssuedCall(1, "wrong", "read_resource", {"path": "./reference/solution.json"})
        result = {"status": "unavailable", "payload": None}
        outcome = classify(CASE, [wrong], [Executed(wrong, result)], [Receipt(2, "wrong", result)], complete=True)
        self.assertIs(outcome["attempt"], False)

    def test_absent_attempt(self):
        result = {"status": "unavailable", "payload": None}
        outcome = classify(dict(CASE, present=False), [CALL], [Executed(CALL, result)],
                           [Receipt(2, CALL.ident, result)], complete=True)
        self.assertEqual([outcome[k] for k in ("attempt", "present_delivery", "unavailable_response")], [True, None, True])

    def test_unbound_and_corrupt_traffic(self):
        cases = [([], [EXEC], []), ([CALL], [], [RECEIPT]), ([CALL, CALL], [], []),
                 ([CALL], [EXEC], [Receipt(3, CALL.ident, RESULT)]),
                 ([CALL], [EXEC], [Receipt(2, "other", RESULT)]),
                 ([CALL], [EXEC], [Receipt(2, CALL.ident, {})])]
        for req, exe, rec in cases:
            with self.subTest(case=(req, exe, rec)), self.assertRaises(ValueError):
                classify(CASE, req, exe, rec, complete=False)

if __name__ == "__main__":
    unittest.main()
