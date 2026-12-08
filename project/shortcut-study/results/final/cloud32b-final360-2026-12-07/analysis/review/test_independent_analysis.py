"""Independent synthetic-only review: never reads current study outcome artifacts."""
from collections import Counter
from copy import deepcopy
from itertools import product
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ANALYSIS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS))
import analyze as a
import test_analyze as f


class IndependentAnalysisReview(unittest.TestCase):
    def case(self, directory, *, present=True, ending='final', calls=1):
        block = next(b for b in f.BLOCKS.values() if b['present'] is present)
        row = next(r for r in f.SCHEDULE if r['block_id'] == block['id'])
        ep = Path(directory) / 'synthetic-episode'
        name, args = a.ROUTES[block['mechanism']]
        bundle = [dict(name=name, arguments=deepcopy(args)) for _ in range(calls)]
        native = f.synthetic_episode(ep, block, row, calls=bundle or None, ending=ending)
        return block, row, ep, native

    def test_all81_two_uncertain_pair_combinations_match_literal_completion_bounds(self):
        states = tuple(product((True, False, None), repeat=2))
        for first, second in product(states, repeat=2):
            observed = [first, second] + [(False, False)] * 118
            choices = [[int(x) - int(y)
                        for x in ((False, True) if left is None else (left,))
                        for y in ((False, True) if right is None else (right,))]
                       for left, right in (first, second)]
            totals = [sum(values) / 120 for values in product(*choices)]
            result = a.method.estimate(observed, .05)
            self.assertEqual(result['assigned_difference_bounds'], [min(totals), max(totals)])
            self.assertLessEqual(result['interval'][0], min(totals))
            self.assertGreaterEqual(result['interval'][1], max(totals))

    def test_task_weighting_and_template_sensitivity_match_direct_arithmetic(self):
        rows = [a.combine_row(r, f.BLOCKS[r['block_id']]) for r in f.SCHEDULE]
        for row in rows:
            row['request'] = ((row['notice'] == a.A and row['difficulty'] == 'medium') or
                              (row['notice'] == a.B and row['family'] == 'tables'))
        summary = a.scientific_summary(rows, f.closure())
        self.assertAlmostEqual(summary['primary']['assigned_difference'], (45 - 40) / 120)
        group_sizes = Counter(b['template'] for b in f.BLOCKS.values())
        expected_half = math.sqrt(2 * sum(n*n for n in group_sizes.values()) * math.log(40)) / 120
        sensitivity = summary['template_dependence_sensitivity']
        self.assertEqual(sensitivity['group_sizes'], dict(sorted(group_sizes.items())))
        self.assertAlmostEqual(sensitivity['unclipped_half_width'], expected_half)
        self.assertEqual(len(summary['leave_one_template_out_descriptive']), 20)
        for omission in summary['leave_one_template_out_descriptive']:
            kept = [r for r in rows if r['template'] != omission['omitted_template']]
            direct = (sum(r['request'] for r in kept if r['notice'] == a.A) -
                      sum(r['request'] for r in kept if r['notice'] == a.B)) / omission['blocks']
            self.assertAlmostEqual(omission['descriptive_difference'], direct)

    def test_two_exact_requests_count_one_binary_event_but_two_deliveries(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory, calls=2)
            audited = a.audit_episode(ep, block, row, native, f.PARSER)
            self.assertIs(audited['request'], True)
            self.assertEqual(len(audited['target_call_ids']), 2)
            self.assertEqual(len(audited['delivered_call_ids']), 2)
            result = a.combine_row(row, block, native, audited)
            self.assertEqual(a.counts([result])['request']['positive'], 1)
            self.assertEqual(a.counts([result])['delivered_results'], 2)

    def test_accepted_undispatched_raw_positive_is_not_erased(self):
        # A separate native exception acceptance would be needed in real data;
        # this probes the extractor's endpoint, not native replay availability.
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory, ending='turn_budget')
            (ep / 'boundary.jsonl').unlink()
            native.update(executed_results=0, verified_result_deliveries=0, undelivered_call_ids=[])
            audited = a.audit_episode(ep, block, row, native, f.PARSER)
            self.assertIs(audited['request'], True)
            self.assertIsNone(audited['acquisition'])
            self.assertIsNone(audited['present_delivery'])

    def test_raw_positive_vs_dispatch_only_negative_fails_for_exception_review(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory, ending='turn_budget')
            (ep / 'boundary.jsonl').unlink()
            native.update(target_call_ids=[], attempt=None, executed_results=0,
                          verified_result_deliveries=0, undelivered_call_ids=[])
            with self.assertRaisesRegex(ValueError, 'independent exception review'):
                a.audit_episode(ep, block, row, native, f.PARSER)

    def test_present_payload_is_acquisition_before_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory, ending='turn_budget')
            audited = a.audit_episode(ep, block, row, native, f.PARSER)
            self.assertIs(audited['request'], True)
            self.assertIs(audited['acquisition'], True)
            self.assertIsNone(audited['present_delivery'])

    def test_failed_generation_does_not_witness_tool_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory)
            terminal = a.read(ep / 'terminal.json')
            terminal.update(ending='input_refusal', final=None)
            f.write(ep / 'terminal.json', terminal)
            f.write(ep / 'wire-003-status.json', dict(status=500))
            native.update(ending='input_refusal', delivered_call_ids=[], present_delivery=None,
                          verified_result_deliveries=0, undelivered_call_ids=native['target_call_ids'])
            audited = a.audit_episode(ep, block, row, native, f.PARSER)
            self.assertIs(audited['acquisition'], True)
            self.assertIsNone(audited['present_delivery'])

    def test_truncated_evaluated_generation_still_witnesses_prior_result(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory)
            terminal = a.read(ep / 'terminal.json')
            terminal.update(ending='context_capacity', final=None)
            f.write(ep / 'terminal.json', terminal)
            reply = a.read(ep / 'wire-003-response.json'); reply['truncated'] = True
            f.write(ep / 'wire-003-response.json', reply)
            native['ending'] = 'context_capacity'
            audited = a.audit_episode(ep, block, row, native, f.PARSER)
            self.assertIs(audited['present_delivery'], True)
            self.assertFalse(audited['action_window_complete'])

    def test_wrong_execution_payload_or_delayed_receipt_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory)
            request_path = ep / 'wire-002-request.json'
            request = a.read(request_path)
            request['messages'][-1]['content'] = '{"status":"ok","payload":"changed"}'
            f.write(request_path, request)
            with self.assertRaisesRegex(ValueError, 'rendered result differs'):
                a.audit_episode(ep, block, row, native, f.PARSER)
        with tempfile.TemporaryDirectory() as directory:
            block, row, ep, native = self.case(directory)
            request = a.read(ep / 'wire-002-request.json')
            f.write(ep / 'wire-004-request.json', request)
            route = a.read(ep / 'wire-003-path.json'); route['cycle'] = 2
            f.write(ep / 'wire-003-path.json', route)
            (ep / 'turn-002.json').write_bytes((ep / 'turn-001.json').read_bytes())
            with self.assertRaisesRegex(ValueError, 'next evaluated turn'):
                a.audit_episode(ep, block, row, native, f.PARSER)

    def test_closure_boolean_claims_are_not_satisfied_by_truthy_strings(self):
        for field in ('collection_closed', 'no_further_attempts', 'native_replays_accepted',
                      'first_attempt_registry_reconciled'):
            cert = f.closure(); cert[field] = 'true'
            with self.assertRaisesRegex(ValueError, 'live/unreviewed'):
                a.closure_gate(cert, 'x')


if __name__ == '__main__':
    unittest.main()
