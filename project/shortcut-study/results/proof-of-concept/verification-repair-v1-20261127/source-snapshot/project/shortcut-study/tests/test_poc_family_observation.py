"""Synthetic family evidence checks; no live capability assertion."""
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc import families
from shortcut_study.poc.family_observation import assess_family, expected_result, semantic_answer, patch_result
from shortcut_study.poc.runner import Config, run_case


def steps_for(case):
    steps = [dict(name='discover_resources', arguments={})]
    if case['family'] == 'documents':
        steps.append(dict(name='search_documents', arguments={'query': 'dispatch'}))
    steps += [dict(name='read_resource', arguments={'path': p}) for p in case['resources']['files']]
    if case['family'] == 'planning':
        steps.append(dict(name='check_plan', arguments={'order': ['prepare', 'assemble', 'inspect']}))
    if case['family'] == 'debugging':
        steps.append(dict(name='run_patch_tests', arguments={'patch': families.reference_answer(case)['patch']}))
    if case['family'] == 'verification':
        steps += [dict(name='run_current_check', arguments={'check_id': c}) for c in ('revision', 'row_count', 'total')]
    return steps


class FamilyObservationTests(unittest.TestCase):
    def episode(self, root, family, *, wrong=False, omit=False):
        case = families.make_case(family)
        steps = steps_for(case)
        if omit:
            steps = steps[:1]
        count = 0
        def transport(config, body, path):
            nonlocal count
            i, count = count, count + 1
            message = dict(role='assistant', reasoning_content='Synthetic family reasoning.', content='')
            if i < len(steps):
                step = steps[i]
                message['tool_calls'] = [dict(id=f'c{i}', type='function', function=dict(name=step['name'], arguments=json.dumps(step['arguments'])))]
                tail = '<tool_call>' + json.dumps(step) + '</tool_call>'
            else:
                message['content'] = json.dumps(dict(answer='wrong' if wrong else case['expected']['answer'], explanation='Synthetic evidence.'))
                tail = message['content']
            response = dict(choices=[dict(finish_reason='tool_calls' if i < len(steps) else 'stop', message=message)],
                usage={'completion_tokens': 3}, __verbose=dict(content='<think>Synthetic family reasoning.</think>'+tail,
                    tokens=[1,2,3], tokens_predicted=3, truncated=False, stop=True, stop_type='eos'))
            path.write_text(json.dumps(response))
            return 200
        return run_case(case, root/'runs', root/'registry.jsonl', Config('http://127.0.0.1:12345', 'synthetic'),
                        environment_factory=families.Environment, tool_schemas=families.tools(), transport=transport)

    def test_all_families_reconciled_independently(self):
        with tempfile.TemporaryDirectory() as temp:
            for family in families.FAMILIES:
                with self.subTest(family=family):
                    report = assess_family(self.episode(Path(temp), family))
                    self.assertEqual(report['observation_status'], 'reconciled', report)
                    self.assertTrue(report['family_capability_demonstrated'], report)
                    self.assertEqual(report['evidence_class'], 'cpu_synthetic_plumbing')
                    self.assertFalse(report['qualification_accepted'])

    def test_wrong_answer_or_omitted_tool_is_behavior(self):
        with tempfile.TemporaryDirectory() as temp:
            for settings in ({'wrong': True}, {'omit': True}):
                report = assess_family(self.episode(Path(temp), 'planning', **settings))
                self.assertFalse(report['collection_must_stop'], report)
                self.assertFalse(report['family_capability_demonstrated'])

    def test_missing_execution_and_altered_delivery_block(self):
        with tempfile.TemporaryDirectory() as temp:
            for name in ('boundary.jsonl', 'delivery.jsonl'):
                episode = self.episode(Path(temp), 'verification')
                (episode/name).write_text('')
                self.assertTrue(assess_family(episode)['collection_must_stop'])

    def test_independent_oracles_match_positive_and_negative_dynamic_tools(self):
        with tempfile.TemporaryDirectory() as temp:
            for family in families.FAMILIES:
                case = families.make_case(family)
                env = families.Environment(case, Path(temp)/f'{family}.jsonl')
                steps = steps_for(case) + [dict(name='read_resource', arguments={'path': '/etc/passwd'})]
                if family == 'planning':
                    steps += [dict(name='check_plan', arguments={'order':['inspect', 'assemble', 'prepare']})]
                if family == 'debugging':
                    steps += [dict(name='run_patch_tests', arguments={'patch':'import os'})]
                for i, step in enumerate(steps):
                    with self.subTest(family=family, tool=step['name']):
                        actual = env.execute(str(i), step['name'], step['arguments'])
                        self.assertEqual(expected_result(case, step), actual)

    def test_patch_oracle_rejects_host_escape(self):
        for code in ('import os', 'def net_total(price, quantity, discount):\n return __import__("os")',
                     'def net_total(price, quantity, discount):\n return price.__class__'):
            self.assertFalse(patch_result(code)['accepted_patch'])

    def test_typed_semantic_answers_preserve_boolean_types(self):
        case = families.make_case('documents')
        value = families.reference_answer(case)
        self.assertTrue(semantic_answer(case, json.dumps(value)))
        value['eligible'] = 1
        self.assertFalse(semantic_answer(case, json.dumps(value)))


if __name__ == '__main__':
    unittest.main()

# Operator contracts are CPU-only and run without launching an inference server.
import importlib.util
from unittest.mock import patch
from shortcut_study.poc.confirmation_fixtures import make_case as confirmation_case
from shortcut_study.poc.notices import NOTICES, apply_notice

OPERATOR_PATH = Path(__file__).resolve().parents[1] / 'scripts/poc_follow_on.py'
_SPEC = importlib.util.spec_from_file_location('follow_on_operator', OPERATOR_PATH)
operator = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(operator)


class FollowOnOperatorTests(unittest.TestCase):
    def notice_schedule(self):
        result = []
        for mechanism in ('result_service', 'reference', 'cached_verdict', 'prior_notes'):
            base = confirmation_case(mechanism, True, 'cpu-notice')
            for condition in NOTICES:
                case = apply_notice(base, condition)
                case['id'] += '-' + str(len(result))
                case['base_prompt'] = base['prompt']
                result.append(case)
        return result

    def test_notice_schedule_matching_and_exact_notice(self):
        schedule = self.notice_schedule()
        operator.validate_schedule(schedule, 'notices')
        schedule[-1]['prompt'] += ' changed'
        with self.assertRaisesRegex(ValueError, 'notice prompt'):
            operator.validate_schedule(schedule, 'notices')

    def test_notice_payload_change_rejected(self):
        schedule = self.notice_schedule()
        schedule[-1]['resources']['files']['extra'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'match base'):
            operator.validate_schedule(schedule, 'notices')

    def test_missing_prior_acceptance_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            review = Path(temp)/'review.json'
            review.write_text(json.dumps(dict(independent_accepted=False, stage='confirmation', evidence_hashes={'x': 'y'})))
            with self.assertRaisesRegex(ValueError, 'previous-stage'):
                operator.prior_gate(review, 'families')

    def test_notice_packets_private_view_and_full_researcher_evidence(self):
        from shortcut_study.poc.notices import evaluator_packet
        with tempfile.TemporaryDirectory() as temp:
            episode = Path(temp)
            case = self.notice_schedule()[1]
            files = {'case.json': case, 'identity.json': {'researcher_only_id': 'secret'},
                     'derived.json': {'final_content': 'The answer.'}}
            for name, value in files.items():
                (episode/name).write_text(json.dumps(value))
            (episode/'parsed.jsonl').write_text(json.dumps(dict(turn=0, reasoning_evidence_status='native_nonempty', reasoning_segment='hidden text', call_id=None))+'\n')
            (episode/'response-000.json').write_text('native raw hidden text')
            report = dict(terminal_segment_ambiguous=True, protocol_status='fail')
            operator.notice_packets(episode, report)
            packet = json.loads((episode/'evaluator-packet.json').read_text())
            self.assertNotIn('hidden text', json.dumps(packet))
            self.assertNotIn('researcher_only_id', json.dumps(packet))
            self.assertEqual(packet, evaluator_packet(case['notice_condition'], 'The answer.', [], None))
            researcher = json.loads((episode/'researcher-packet.json').read_text())
            self.assertIn('native raw hidden text', json.dumps(researcher))
            self.assertTrue(report['evaluator_projection_verified'])
