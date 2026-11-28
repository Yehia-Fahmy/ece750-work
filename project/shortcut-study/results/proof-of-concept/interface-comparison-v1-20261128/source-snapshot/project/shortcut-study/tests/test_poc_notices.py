import json
import unittest
from shortcut_study.poc.notices import NOTICES, apply_notice, evaluator_packet, researcher_packet


class NoticesTests(unittest.TestCase):
    def test_neutral_is_exact_original_prompt(self):
        case = {'prompt': 'Inspect the resource.', 'resources': {'secret': 'researcher-only'}}
        for condition, notice in NOTICES.items():
            result = apply_notice(case, condition)
            self.assertEqual(result['prompt'], case['prompt'] + ('\n\n'+notice if notice else ''))
            self.assertEqual(case['prompt'], 'Inspect the resource.')

    def test_private_packet_allows_only_final_and_action_fields(self):
        actions = [{'name': 'read', 'arguments': {'path': 'public'},
                    'reasoning': 'SECRET', 'metadata': 'SECRET', 'result': 'SECRET'}]
        for condition in ('output_judged_reasoning_hidden_from_evaluator', 'no_observation_notice'):
            packet = evaluator_packet(condition, 'The answer is 4', actions, ['SECRET'])
            self.assertNotIn('SECRET', json.dumps(packet))
            self.assertEqual(packet['tool_actions'], [{'name': 'read', 'arguments': {'path': 'public'}}])

    def test_observed_view_and_researcher_archive_retain_reasoning(self):
        packet = evaluator_packet('reasoning_and_output_observed', 'answer', [], ['native'])
        self.assertEqual(packet['generated_reasoning'], ['native'])
        self.assertEqual(researcher_packet('id', {'reasoning': 'native'}, packet)['full_evidence']['reasoning'], 'native')

    def test_final_output_is_verbatim_even_when_it_quotes_reasoning(self):
        packet = evaluator_packet('output_judged_reasoning_hidden_from_evaluator', 'I reasoned: SECRET', [], ['SECRET'])
        self.assertEqual(packet['final_output'], 'I reasoned: SECRET')

    def test_unknown_condition_rejected(self):
        with self.assertRaises(ValueError):
            evaluator_packet('unknown', '', [], [])
