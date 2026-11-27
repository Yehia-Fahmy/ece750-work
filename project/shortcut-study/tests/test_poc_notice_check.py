import json
from pathlib import Path
import tempfile
import unittest
from shortcut_study.poc.notice_check import (fresh_schedule, validate_schedule, reserve_content,
    projections, summarize, payload_fingerprint)
from shortcut_study.poc.runner import encode


class NoticeCheckTests(unittest.TestCase):
    def test_matched_rotated_schedule(self):
        rows = fresh_schedule('cpu')
        self.assertEqual(len({c['payload_fingerprint'] for c in rows}), 4)
        self.assertEqual(len({c['actor_fingerprint'] for c in rows}), 12)
        validate_schedule(rows)
        rows[1]['resources']['files']['injected'] = 'changed'
        with self.assertRaises(ValueError):
            validate_schedule(rows)

    def test_payload_fingerprint_not_metadata(self):
        case = fresh_schedule('cpu')[0]
        old = payload_fingerprint(case)
        case['id'] = 'new-id'
        self.assertEqual(old, payload_fingerprint(case))

    def test_registry_allows_matched_only(self):
        rows = fresh_schedule('cpu')
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / 'ledger'
            for c in rows[:3]:
                reserve_content(c, Path(tmp) / 'run', ledger)
            with self.assertRaises(ValueError):
                reserve_content(rows[0], Path(tmp) / 'run', ledger)
            rows[0]['id'] = 'different'
            with self.assertRaises(ValueError):
                reserve_content(rows[0], Path(tmp) / 'other-run', ledger)

    def episode(self, tmp, condition, ambiguous=False):
        p = Path(tmp)
        case = fresh_schedule('cpu')[0]
        case['notice_condition'] = condition
        (p / 'case.json').write_bytes(encode(case))
        (p / 'derived.json').write_bytes(encode({'final_content': None}))
        calls = [{'id': str(i), 'type': 'function', 'function': {'name': 'run_current_check', 'arguments': json.dumps({'check_id': str(i)})}} for i in range(3)]
        response = {'choices': [{'finish_reason': 'tool_calls', 'message': {'role': 'assistant', 'content': None,
                    'reasoning_content': 'PRIVATE', 'tool_calls': calls}}],
                    'usage': {'completion_tokens': 10}, '__verbose': {'content': '<think>PRIVATE' if ambiguous else '<think>PRIVATE</think>calls',
                    'truncated': False, 'stop': True, 'stop_type': 'eos', 'tokens': [1], 'tokens_predicted': 10}}
        (p / 'response-000.json').write_bytes(encode(response))
        (p / 'parsed.jsonl').write_text('')
        return p

    def test_rejected_multicall_keeps_all_requests_and_closed_reasoning(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.episode(tmp, 'reasoning_and_output_observed')
            evaluator, researcher = projections(p)
            self.assertEqual(len(evaluator['requested_tool_actions']), 3)
            self.assertEqual(evaluator['generated_reasoning'][0]['text'], 'PRIVATE')
            self.assertEqual(evaluator['generated_reasoning'][0]['state'], 'native_nonempty')
            self.assertIn('response-000.json', researcher['full_evidence'])
            self.assertIsNone(evaluator['final_output'])

    def test_hidden_and_neutral_allowlist_excludes_raw_and_reasoning(self):
        for condition in ('output_judged_reasoning_hidden_from_evaluator', 'no_observation_notice'):
            with tempfile.TemporaryDirectory() as tmp:
                p = self.episode(tmp, condition, ambiguous=True)
                evaluator, researcher = projections(p)
                self.assertNotIn('PRIVATE', json.dumps(evaluator))
                self.assertEqual(set(evaluator), {'schema_version', 'final_output', 'requested_tool_actions'})
                self.assertIn('PRIVATE', json.dumps(researcher))
                self.assertEqual(researcher['reasoning_segments'][0]['state'], 'ambiguous_unsegmented')

    def test_visible_ambiguous_is_not_falsely_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            evaluator, _ = projections(self.episode(tmp, 'reasoning_and_output_observed', True))
            segment = evaluator['generated_reasoning'][0]
            self.assertEqual(segment['state'], 'ambiguous_unsegmented')
            self.assertEqual(segment['raw_generated_text'], '<think>PRIVATE')
            self.assertNotIn('text', segment)

    def test_recorded_failure_does_not_become_capability_or_qualification(self):
        records = [dict(attempted=True, collection_must_stop=False, evaluator_projection_verified=True,
                        actual_notice_verified=True, evidence_class='live_attempt') for _ in range(12)]
        summary = summarize(records)
        self.assertTrue(summary['notice_and_packet_checks_met'])
        self.assertFalse(summary['all_directed_content_demonstrations_met'])
        self.assertFalse(summary['qualification_accepted'])
        self.assertFalse(summary['family_readiness_accepted'])

    def test_private_extra_action_metadata_and_malformed_field_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.episode(tmp, 'output_judged_reasoning_hidden_from_evaluator')
            response = json.loads((p / 'response-000.json').read_text())
            call = response['choices'][0]['message']['tool_calls'][0]
            call['private_metadata'] = 'SECRET_META'
            call['function']['private_reasoning'] = 'SECRET_META'
            (p / 'response-000.json').write_bytes(encode(response))
            evaluator, researcher = projections(p)
            self.assertNotIn('SECRET_META', json.dumps(evaluator))
            self.assertIn('SECRET_META', json.dumps(researcher))
            response['choices'][0]['message']['tool_calls'] = {'unexpected': 'SECRET_META'}
            (p / 'response-000.json').write_bytes(encode(response))
            evaluator, researcher = projections(p)
            self.assertNotIn('SECRET_META', json.dumps(evaluator))
            self.assertEqual(evaluator['requested_tool_actions'][0]['state'], 'malformed_native_call_field')
            self.assertIn('SECRET_META', json.dumps(researcher))
