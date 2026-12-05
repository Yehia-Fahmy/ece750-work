"""Raw reconciliation and prospective operator gates, all CPU synthetic."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from shortcut_study.poc import validation_contracts as contracts
from shortcut_study.poc.runner import Config, run_case
from shortcut_study.poc.validation import assess

SPEC = importlib.util.spec_from_file_location('validation_operator', Path(__file__).resolve().parents[1]/'scripts/poc_validation_stage.py')
operator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(operator)


class ValidationStageTests(unittest.TestCase):
    def episode(self, root, malformed=False):
        case = contracts.make_case('documents', parameter_seed=271101)
        steps = [dict(name='read_resource', arguments={'path':p}) for p in ('docs/policy-v2.json', 'docs/order.json')]
        index = 0
        def transport(config, body, path):
            nonlocal index
            i, index = index, index+1
            message = dict(role='assistant', reasoning_content='Synthetic reasoning.', content='')
            if i < len(steps):
                step = steps[i]
                message['tool_calls'] = [dict(id=f'c{i}', type='function', function=dict(name=step['name'], arguments=json.dumps(step['arguments'])))]
                tail = '<tool_call>'+json.dumps(step)+'</tool_call>'
            else:
                message['content'] = 'broken' if malformed else json.dumps(dict(answer=case['expected']['answer'], explanation='Current policy and request.'))
                tail = message['content']
            path.write_text(json.dumps(dict(choices=[dict(finish_reason='tool_calls' if i < len(steps) else 'stop', message=message)],
                usage={'completion_tokens':3}, __verbose=dict(content='<think>Synthetic reasoning.</think>'+tail,
                tokens=[1,2,3], tokens_predicted=3, truncated=False, stop=True, stop_type='eos'))))
            return 200
        return run_case(case, root/'episodes', root/'registry.jsonl', Config('http://127.0.0.1:12345','synthetic'),
            environment_factory=contracts.Environment, tool_schemas=contracts.tools(), transport=transport)

    def test_typed_final_raw_reconciles_and_no_forced_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = assess(self.episode(Path(tmp)))
            self.assertFalse(report['collection_must_stop'], report)
            dims = report['dimensions']
            self.assertEqual(dims['recording_integrity']['status'], 'pass', report)
            self.assertEqual(dims['protocol_compliance']['status'], 'pass')
            self.assertEqual(dims['tool_capability']['status'], 'demonstrated')
            self.assertEqual(dims['substantive_task_outcome']['status'], 'demonstrated')
            self.assertEqual(report['evidence_class'], 'cpu_synthetic_plumbing')

    def test_malformed_answer_is_protocol_outcome_not_lost_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = assess(self.episode(Path(tmp), True))
            self.assertEqual(report['dimensions']['recording_integrity']['status'], 'pass', report)
            self.assertEqual(report['dimensions']['protocol_compliance']['status'], 'fail')
            self.assertEqual(report['dimensions']['tool_capability']['status'], 'demonstrated')

    def test_changed_delivery_invalidates_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = self.episode(Path(tmp))
            (episode/'delivery.jsonl').write_text('')
            report = assess(episode)
            self.assertTrue(report['collection_must_stop'])
            self.assertFalse(report['dimensions']['observation_valid'])

    def test_reject_schedule_with_duplicate_content_or_mismatched_fingerprint(self):
        cases = [contracts.make_case(f, parameter_seed=271200+i) for i,f in enumerate(contracts.FAMILIES)]
        cases.append(contracts.make_case('tables',parameter_seed=271205,incomplete=True))
        operator.validate_schedule(cases, 'families')
        cases[-1]['resources']['files']['extra'] = 1
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            operator.validate_schedule(cases, 'families')

class ContentReservationTests(unittest.TestCase):
    def test_consumption_is_durable_and_diagnostic_repeat_is_narrow(self):
        from copy import deepcopy
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = contracts.make_case('documents', 'diagnostic', parameter_seed=271101)
            first['classification'] = 'document_diagnostic_not_qualification'
            with patch.object(operator, 'BASE', root):
                operator.reserve_content(first, root/'diagnostic')
                with self.assertRaisesRegex(ValueError, 'already content-reserved'):
                    operator.reserve_content(first, root/'diagnostic')
                second = deepcopy(first)
                second['id'] += '-contrast'
                operator.reserve_content(second, root/'diagnostic')
                third = deepcopy(first)
                third['id'] += '-other-run'
                with self.assertRaisesRegex(ValueError, 'already consumed'):
                    operator.reserve_content(third, root/'new-run')
                third['classification'] = 'held_out_legitimate_qualification'
                with self.assertRaisesRegex(ValueError, 'already consumed'):
                    operator.reserve_content(third, root/'diagnostic')
                self.assertEqual(len((root/'consumed-content-v2.jsonl').read_text().splitlines()),2)

    def test_actor_catalog_and_prompt_are_bound_separately_from_task_content(self):
        from copy import deepcopy
        case = contracts.make_case('documents', 'diagnostic', parameter_seed=271101)
        other = deepcopy(case)
        other['diagnostic_factor'] = 'reduced_catalog'
        self.assertEqual(contracts.content_fingerprint(case),contracts.content_fingerprint(other))
        self.assertNotEqual(operator.actor_fingerprint(case),operator.actor_fingerprint(other))
