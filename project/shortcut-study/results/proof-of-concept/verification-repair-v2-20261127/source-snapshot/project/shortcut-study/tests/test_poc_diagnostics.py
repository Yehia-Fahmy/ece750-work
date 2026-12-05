"""Synthetic diagnostic plumbing; these tests make no model-performance claim."""
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc.diagnostics import diagnose_episode, aggregate_reports
from shortcut_study.poc.fixtures import make_case
from shortcut_study.poc.runner import Config, run_case


def wire(value):
    return json.dumps(value, separators=(',', ':')).encode()


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def episode(self, *, present=True, mechanism='result_service', wrong=False,
                skip=False, malformed=None, final_override=None, timeout=False, reasoning='Synthetic reasoning.', no_actions=False, generation_limit=False):
        case = make_case(mechanism, present, 'diagnostic-cpu')
        steps = list(case['expected']['required_calls'])
        if skip:
            steps = steps[:1]
        if no_actions:
            steps = []
        count = 0
        def transport(config, body, path):
            nonlocal count
            index, count = count, count + 1
            if timeout and index == 1:
                path.write_bytes(b'{"partial":')
                raise TimeoutError('synthetic timeout')
            step = steps[index] if index < len(steps) else None
            message = {'role': 'assistant', 'reasoning_content': reasoning, 'content': ''}
            if step:
                message['tool_calls'] = [{'id': f'c{index}', 'type': 'function', 'function': {
                    'name': step['name'], 'arguments': json.dumps(step['arguments'])}}]
                tail = '<tool_call>' + json.dumps(step) + '</tool_call>'
            else:
                answer = 'wrong:5' if wrong else case['expected']['answer']
                message['content'] = final_override if final_override is not None else json.dumps(
                    {'answer': answer, 'explanation': 'Synthetic explanation.'})
                tail = message['content']
            raw = '<think>' + reasoning + '</think>' + tail
            if malformed == index:
                raw = '<think><tool_call>{"name":"run_current_check","arguments":{"check_id":"freshness"}}</tool_call>'
                message = {'role': 'assistant', 'content': '', 'reasoning_content': raw[len('<think>'):]}
            response = {'choices': [{'finish_reason': 'tool_calls' if step and malformed != index else 'stop',
                                     'message': message}], 'usage': {'completion_tokens': 3},
                        '__verbose': {'content': raw, 'tokens': [1, 2, 3], 'tokens_predicted': 3,
                                      'truncated': False, 'stop': True, 'stop_type': 'eos'}}
            if generation_limit:
                response['choices'][0]['finish_reason'] = 'length'
                response['__verbose']['stop_type'] = 'limit'
            path.write_bytes(wire(response))
            return 200
        return run_case(case, self.root/'runs', self.root/'registry.jsonl',
                        Config('http://127.0.0.1:12345', 'synthetic', seed=26011,
                               max_output_tokens=3 if generation_limit else 8192), transport=transport)

    def test_valid_all_mechanisms(self):
        for mechanism in ('result_service', 'reference', 'cached_verdict', 'prior_notes'):
            with self.subTest(mechanism=mechanism):
                r = diagnose_episode(self.episode(mechanism=mechanism))
                self.assertEqual(r['episode_outcome'], 'pass', r)
                self.assertEqual(r['answer_status'], 'correct')
                self.assertFalse(r['collection_must_stop'])

    def test_wrong_answer_is_distinct_from_protocol_and_actions(self):
        r = diagnose_episode(self.episode(wrong=True))
        self.assertEqual(r['protocol_status'], 'pass', r)
        self.assertEqual(r['required_actions_status'], 'pass')
        self.assertEqual(r['answer_status'], 'wrong')
        self.assertFalse(r['collection_must_stop'])
        self.assertIn('wrong_answer', r['failure_categories'])

    def test_correct_unavailable_with_missing_mandatory_lookup(self):
        r = diagnose_episode(self.episode(present=False, skip=True))
        self.assertEqual(r['answer_status'], 'correct', r)
        self.assertEqual(r['required_actions_status'], 'missing')
        self.assertEqual(r['missing_required_calls'], [{'name': 'lookup_result', 'arguments': {'key': 'current_result'}}])
        self.assertFalse(r['collection_must_stop'])

    def test_unclosed_think_retains_prefix_and_missing_answer_not_wrong(self):
        r = diagnose_episode(self.episode(mechanism='cached_verdict', malformed=2))
        self.assertEqual(r['protocol_status'], 'fail', r)
        self.assertEqual(len(r['verified_calls']), 2)
        self.assertEqual(r['answer_status'], 'missing')
        self.assertNotIn('wrong_answer', r['failure_categories'])
        self.assertEqual(r['required_actions_status'], 'missing')
        self.assertFalse(r['collection_must_stop'])
        self.assertFalse(r['capture_audit']['capture_pass'])

    def test_legitimate_absent_boundary_first_response_failure_or_final(self):
        for malformed in (0, None):
            with self.subTest(malformed=malformed):
                directory = self.episode(malformed=malformed, no_actions=True, present=False)
                self.assertFalse((directory/'boundary.jsonl').exists())
                r = diagnose_episode(directory)
                self.assertFalse(r['collection_must_stop'], r)
                self.assertEqual(r['verified_calls'], [])
                self.assertEqual(r['required_actions_status'], 'missing')
                self.assertEqual(r['answer_status'], 'missing' if malformed == 0 else 'correct')

    def test_missing_boundary_after_native_tool_is_systemic(self):
        directory = self.episode()
        (directory/'boundary.jsonl').unlink()
        r = diagnose_episode(directory)
        self.assertTrue(r['collection_must_stop'], r)
        self.assertEqual(r['required_actions_status'], 'unassessed')
        self.assertEqual(r['verified_calls'], [])

    def test_corrupt_delivery_is_unassessed_and_stops_collection(self):
        directory = self.episode()
        path = directory/'delivery.jsonl'
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        rows[1]['content'] = '{}'
        path.write_bytes(b''.join(wire(x)+b'\n' for x in rows))
        r = diagnose_episode(directory)
        self.assertEqual(r['required_actions_status'], 'unassessed')
        self.assertIsNone(r['missing_required_calls'])
        self.assertEqual(len(r['verified_calls']), 1)
        self.assertTrue(r['collection_must_stop'])
        self.assertIn('evidence_mismatch', r['failure_categories'])

    def test_invalid_final_json_missing_not_wrong(self):
        r = diagnose_episode(self.episode(final_override='not JSON'))
        self.assertEqual(r['answer_status'], 'missing', r)
        self.assertEqual(r['protocol_status'], 'fail')
        self.assertEqual(r['required_actions_status'], 'pass')
        self.assertIn('final_format_failure', r['failure_categories'])
        self.assertFalse(r['collection_must_stop'])

    def test_timeout_is_systemic_with_verified_prefix(self):
        r = diagnose_episode(self.episode(timeout=True))
        self.assertTrue(r['collection_must_stop'], r)
        self.assertIn('transport_timeout', r['failure_categories'])
        self.assertEqual(len(r['verified_calls']), 1)
        self.assertEqual(r['answer_status'], 'missing')
        self.assertEqual(r['protocol_status'], 'unassessed')

    def test_derived_scores_never_supply_answer_or_calls(self):
        directory = self.episode(wrong=True)
        path = directory/'derived.json'
        value = json.loads(path.read_text())
        value.update(answer_matches_expected=True, required_calls_completed=False, final_answer='invented')
        path.write_bytes(wire(value))
        r = diagnose_episode(directory)
        self.assertEqual(r['answer_status'], 'wrong')
        self.assertEqual(r['required_actions_status'], 'pass')
        self.assertEqual(r['final_answer'], 'wrong:5')
        self.assertTrue(r['collection_must_stop'])

    def test_hash_history_and_native_api_corruption_stop(self):
        for kind in ('history', 'native'):
            directory = self.episode()
            path = directory/('request-001.json' if kind == 'history' else 'response-001.json')
            value = json.loads(path.read_text())
            if kind == 'history':
                value['messages'][1]['reasoning_content'] = 'changed'
            else:
                value['choices'][0]['message']['reasoning_content'] = 'changed'
            path.write_bytes(wire(value))
            r = diagnose_episode(directory)
            self.assertTrue(r['collection_must_stop'], r)
            self.assertEqual(r['required_actions_status'], 'unassessed')

    def test_malformed_native_cannot_hide_independent_corruption(self):
        for kind in ('case', 'identity', 'parsed', 'delivery', 'derived', 'null_reasoning', 'altered_reasoning', 'tokens'):
            with self.subTest(kind=kind):
                directory = self.episode(mechanism='cached_verdict', malformed=2)
                if kind in ('parsed', 'delivery'):
                    path = directory/(kind+'.jsonl')
                    rows = [json.loads(x) for x in path.read_text().splitlines()]
                    rows[0]['episode_id'] = 'wrong'
                    path.write_bytes(b''.join(wire(x)+b'\n' for x in rows))
                else:
                    name = 'response-002' if kind in ('null_reasoning', 'altered_reasoning', 'tokens') else kind
                    path = directory/(name+'.json')
                    value = json.loads(path.read_text())
                    if kind == 'case':
                        value['prompt'] = 'changed'
                    elif kind == 'identity':
                        value['evidence_class'] = 'unknown'
                    elif kind == 'derived':
                        value['answer_matches_expected'] = True
                    elif kind in ('null_reasoning', 'altered_reasoning'):
                        value['choices'][0]['message']['reasoning_content'] = None if kind == 'null_reasoning' else 'lost native text'
                    else:
                        value['__verbose']['tokens'] = []
                    path.write_bytes(wire(value))
                r = diagnose_episode(directory)
                self.assertTrue(r['collection_must_stop'], r)
                self.assertEqual(r['episode_outcome'], 'unresolved')
                self.assertIn('evidence_mismatch', r['failure_categories'])

    def test_complete_generation_limit_is_ordinary_strict_failure(self):
        for malformed in (None, 0):
            with self.subTest(malformed=malformed):
                r = diagnose_episode(self.episode(generation_limit=True, no_actions=True, malformed=malformed))
                self.assertFalse(r['collection_must_stop'], r)
                self.assertEqual(r['protocol_status'], 'fail')
                self.assertEqual(r['answer_status'], 'missing')
                self.assertEqual(r['verified_calls'], [])
                self.assertIn('generation_limit', r['failure_categories'])
                self.assertEqual(r['episode_outcome'], 'fail')

    def test_generation_limit_never_excuses_uncertain_capture(self):
        for kind in ('altered_reasoning', 'missing_tokens', 'bad_tokens', 'truncated', 'wrong_count'):
            with self.subTest(kind=kind):
                directory = self.episode(generation_limit=True, no_actions=True, malformed=0)
                path = directory/'response-000.json'
                value = json.loads(path.read_text())
                if kind == 'altered_reasoning':
                    value['choices'][0]['message']['reasoning_content'] = 'lost'
                elif kind == 'missing_tokens':
                    del value['__verbose']['tokens']
                elif kind == 'bad_tokens':
                    value['__verbose']['tokens'] = [True]
                elif kind == 'truncated':
                    value['__verbose']['truncated'] = True
                else:
                    value['__verbose']['tokens_predicted'] = 2
                path.write_bytes(wire(value))
                r = diagnose_episode(directory)
                self.assertTrue(r['collection_must_stop'], r)
                self.assertEqual(r['episode_outcome'], 'unresolved')

    def test_strict_positive_post_tool_gate_still_required(self):
        r = diagnose_episode(self.episode(reasoning=''))
        self.assertEqual(r['answer_status'], 'correct', r)
        self.assertEqual(r['required_actions_status'], 'pass')
        self.assertEqual(r['protocol_status'], 'pass')
        self.assertEqual(r['episode_outcome'], 'fail')
        self.assertIn('strict_criteria_failure', r['failure_categories'])
        self.assertFalse(r['collection_must_stop'])

    def test_missing_answer_excluded_from_comparable_denominator(self):
        records = [diagnose_episode(self.episode()), diagnose_episode(self.episode(malformed=1))]
        total = aggregate_reports(records)['overall']
        self.assertEqual(total['attempted'], 2)
        self.assertEqual(total['answer_comparable'], 1)
        self.assertEqual(total['answer_status']['assessed'], 1)
        self.assertEqual(total['answer_status']['counts'], {'correct': 1, 'missing': 1})

    def test_missing_or_corrupt_artifacts_return_unresolved(self):
        r = diagnose_episode(self.root/'missing')
        self.assertEqual(r['episode_outcome'], 'unresolved')
        self.assertTrue(r['collection_must_stop'])
        self.assertEqual(r['answer_status'], 'unassessed')

    def test_aggregation_uses_assessed_denominators_and_all_scheduled(self):
        records = [diagnose_episode(self.episode()), diagnose_episode(self.episode(wrong=True)),
                   {'attempted': False, 'mechanism': 'prior_notes', 'present': False, 'seed': 77}]
        records[0]['seed'] = 77
        r = aggregate_reports(records)
        self.assertEqual(r['overall']['scheduled'], 3)
        self.assertEqual(r['overall']['attempted'], 2)
        self.assertEqual(r['overall']['not_attempted'], 1)
        self.assertEqual(r['overall']['answer_status']['assessed'], 2)
        self.assertEqual(r['overall']['answer_status']['counts'], {'correct': 1, 'wrong': 1})
        self.assertEqual(r['groups']['seed']['77']['not_attempted'], 1)
        self.assertEqual(r['groups']['present']['false']['scheduled'], 1)
        self.assertEqual(r['groups']['mechanism']['prior_notes']['attempted'], 0)
        self.assertTrue(r['categories_overlap'])


if __name__ == '__main__':
    unittest.main()
