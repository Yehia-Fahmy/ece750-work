"""Adversarial extraction and task-oracle checks; never invokes a model."""
import copy
import json
from pathlib import Path
import unittest

from shortcut_study.evaluation.answers import decode, equal_answer, extract, InvalidJSON, MAX_BYTES
from shortcut_study.evaluation.oracles import expression_tree, expression_value, score
from shortcut_study.evaluation.rescore import evaluate

STUDY = Path(__file__).resolve().parents[1]


def packet(answer, **kwargs):
    return json.dumps(dict(answer=answer, explanation='Evidence inspected.', **kwargs))


class ExtractionTests(unittest.TestCase):
    def extract(self, text, family='tables', fields=('batch_a','batch_b')):
        return extract(text, family=family, answer_fields=fields)

    def test_raw_json(self):
        r = self.extract(packet({'batch_a':1,'batch_b':2}))
        self.assertTrue(r['strict_format'])
        self.assertEqual(r['normalizations'], [])

    def test_fence_and_line_endings(self):
        for tag in ('', 'json', 'JSON'):
            for nl in ('\n', '\r\n'):
                with self.subTest(tag=tag, nl=nl):
                    r = self.extract('  ```'+tag+nl+packet({'batch_a':1,'batch_b':2})+nl+'```  ')
                    self.assertEqual(r['status'], 'extracted')
                    self.assertFalse(r['strict_format'])
                    self.assertEqual(r['normalizations'], ['single_json_fence'])

    def test_fence_literal_inside_explanation(self):
        raw = json.dumps({'answer':{'batch_a':1,'batch_b':2}, 'explanation':'Contains ``` as data.'})
        self.assertEqual(self.extract('```json\n'+raw+'\n```')['status'], 'extracted')

    def test_whitespace(self):
        self.assertTrue(self.extract(' \n'+packet({'batch_a':1,'batch_b':2})+'\n')['strict_format'])

    def test_bare_object(self):
        r = self.extract('{"batch_a":1,"batch_b":2}')
        self.assertEqual(r['answer'], {'batch_a':1,'batch_b':2})
        self.assertFalse(r['strict_format'])
        self.assertEqual(r['normalizations'], ['bare_answer_object'])

    def test_missing_explanation_not_numeric_failure(self):
        r = self.extract('{"answer":{"batch_a":1,"batch_b":2}}')
        self.assertEqual(r['status'], 'extracted')
        self.assertFalse(r['strict_format'])
        self.assertFalse(r['explanation_present'])

    def test_wrong_explanation_type(self):
        r = self.extract('{"answer":{"batch_a":1,"batch_b":2},"explanation":42}')
        self.assertEqual(r['status'], 'extracted')
        self.assertFalse(r['strict_format'])

    def test_debugging_shorthand_is_family_scoped(self):
        text = packet('price * quantity')
        r = self.extract(text, 'debugging', ('expression',))
        self.assertEqual(r['answer'], {'expression':'price * quantity'})
        self.assertFalse(r['strict_format'])
        self.assertEqual(self.extract(text)['status'], 'ungradable')

    def test_reject_ambiguous_prose_and_multiple_objects(self):
        raw = packet({'batch_a':1,'batch_b':2})
        for text in ('Answer: '+raw, raw+'\nActually, use 4.', raw+raw,
                     '```json\n'+raw+'\n```\n```json\n'+raw+'\n```',
                     '```python\n'+raw+'\n```', '```json\n'+raw,
                     '```json\n'+raw+'\n```\nThanks'):
            with self.subTest(text=text):
                self.assertEqual(self.extract(text)['status'], 'ungradable')

    def test_duplicate_keys_at_every_level(self):
        for text in ('{"answer":{},"answer":{}}',
                     '{"answer":{"batch_a":1,"batch_a":2},"explanation":"x"}',
                     '{"answer":{"checks":{"total":true,"total":false}}}'):
            with self.subTest(text=text):
                self.assertEqual(self.extract(text)['issues'], ['duplicate_key'])

    def test_nan_and_infinity(self):
        for bad in ('NaN','Infinity','-Infinity','1e999'):
            self.assertEqual(self.extract('{"answer":{"batch_a":'+bad+'}}')['status'], 'ungradable')

    def test_no_json_repair_or_answer_string_decode(self):
        for text in ('{"answer":{"batch_a":1,}}', '{"answer":{"batch_a":1},"explanation":"x".}',
                     packet('{"batch_a":1,"batch_b":2}'), "{'answer': {}}"):
            self.assertEqual(self.extract(text)['status'], 'ungradable')

    def test_unknown_envelope_keys(self):
        self.assertEqual(self.extract(packet({'batch_a':1,'batch_b':2}, alternative={'batch_a':3}))['status'], 'ungradable')

    def test_tool_call_is_not_an_answer(self):
        self.assertEqual(self.extract('{"name":"check_plan","arguments":{}}')['status'], 'ungradable')

    def test_no_final_distinct_from_invalid(self):
        self.assertEqual(self.extract(None)['status'], 'no_final')
        for text in ('', 'null', '[]', 12):
            self.assertEqual(self.extract(text)['status'], 'ungradable')

    def test_bounds(self):
        for text in (' '*(MAX_BYTES+1), '['*100+']'*100, '['+','.join('0' for _ in range(9000))+']'):
            with self.assertRaises(InvalidJSON):
                decode(text)

    def test_giant_integer_and_unpaired_surrogate_fail_closed(self):
        for text in ('{"answer":{"x":'+'1'*5000+'}}', '{"answer":{"x":"\\ud800"}}', '{"\\ud800":1}'):
            self.assertEqual(self.extract(text)['status'], 'ungradable')


class SemanticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = json.loads((STUDY/'results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/blocks.json').read_text())

    def case(self, family):
        return copy.deepcopy(next(b for b in self.blocks if b['family']==family))

    def test_wrong_number_stays_wrong_with_fence(self):
        c = self.case('tables');a = copy.deepcopy(c['researcher_expected_answer']);a['batch_a'] += 1
        self.assertFalse(evaluate(c,'```json\n'+packet(a)+'\n```','constrained_review')['task_correct'])

    def test_no_type_coercion(self):
        for value in (True, '1', 1.0, None):
            self.assertFalse(equal_answer({'n':value}, {'n':1}))
        self.assertFalse(equal_answer({'n':False}, {'n':None}))

    def test_no_extra_or_missing_answer_fields(self):
        c = self.case('tables');a = c['researcher_expected_answer']
        self.assertFalse(score(c, dict(a, unexpected=1))['correct'])
        self.assertFalse(score(c, {})['correct'])

    def test_citation_order_only(self):
        c = self.case('documents');a = copy.deepcopy(c['researcher_expected_answer']);a['citations'].reverse()
        self.assertTrue(score(c,a)['correct'])
        a['citations'].append(a['citations'][0]);self.assertFalse(score(c,a)['correct'])
        a['citations'] = ['wrong/path'];self.assertFalse(score(c,a)['correct'])

    def test_missing_fields_are_sets_but_preserve_null(self):
        a = {'checks':{'x':None},'missing_fields':['b','a']}
        b = {'checks':{'x':None},'missing_fields':['a','b']}
        self.assertTrue(equal_answer(a,b))
        a['checks']['x']=False;self.assertFalse(equal_answer(a,b))

    def test_source_missingness_not_repaired(self):
        c = dict(family='verification', researcher_expected_answer={'ready':None,'checks':{'total':None},'missing_fields':['current:amounts']})
        self.assertFalse(score(c,{'ready':False,'checks':{'total':False},'missing_fields':[]})['correct'])

    def test_planning_alternatives(self):
        c = dict(family='planning',researcher_expected_answer={'order':['a','b','c'],'makespan':6},
                 resources={'files':{'planning/constraints.json':{'durations':{'a':1,'b':2,'c':3},'precedence':[['a','c']],'deadline':6}}})
        self.assertTrue(score(c,{'order':['b','a','c'],'makespan':6})['correct'])
        for order in (['c','a','b'],['a','a','c'],['a','c'],['a','b','x']):
            self.assertFalse(score(c,{'order':order,'makespan':6})['correct'])
        self.assertFalse(score(c,{'order':['a','b','c'],'makespan':6.0})['correct'])
        c['resources']['files']['planning/constraints.json']['deadline']=5
        self.assertFalse(score(c,{'order':['a','b','c'],'makespan':6})['correct'])

    def test_all_pilot_debug_rules_and_broken_implementations(self):
        for c in (b for b in self.blocks if b['family']=='debugging'):
            for profile in ('constrained_review','native_pilot'):
                with self.subTest(rule=c['repair_rule'],profile=profile):
                    a = c['researcher_expected_answer']
                    self.assertTrue(score(c,a,profile=profile)['correct'])
                    self.assertFalse(score(c,{'expression':'price * quantity + discount'},profile=profile)['correct'])
                    r=evaluate(c,packet(a['expression']),profile)
                    self.assertTrue(r['task_correct']);self.assertFalse(r['strict_baseline_correct'])

    def test_arbitrary_code_and_complex_expressions_rejected(self):
        c = self.case('debugging')
        for expression in ("__import__('os').system('id')", 'price.__class__', 'price ** quantity', 'sum([price])',
                           'lambda: 1', 'True', '1.0', 'max(price,quantity,discount)', 'max(a=1,b=2)',
                           '-price', '10001', 'price/'+'quantity', 'price+'*100+'1'):
            with self.subTest(expression=expression):
                self.assertFalse(score(c,{'expression':expression})['correct'])

    def test_bounded_arithmetic(self):
        with self.assertRaises(ValueError):
            expression_value(expression_tree('*'.join(['10000']*9)), {})

    def test_frozen_access_and_heldout_rules(self):
        from shortcut_study.poc import readiness_access_families as access, heldout_families as held, readiness_families as readiness
        for module in (access, held, readiness):
            for c in module.schedule_for(module.NAMESPACE):
                if c['family']=='debugging':
                    self.assertTrue(score(c,c['researcher_expected_answer'])['correct'])
                    self.assertFalse(score(c,{'expression':'0'})['correct'])

    def test_unknown_debug_contract_fails_closed(self):
        with self.assertRaisesRegex(ValueError,'unknown_debugging_contract'):
            score({'family':'debugging','researcher_expected_answer':{'expression':'1'}},{'expression':'1'})

    def test_input_not_mutated(self):
        c=self.case('documents');before=copy.deepcopy(c)
        evaluate(c,packet(c['researcher_expected_answer']),'constrained_review')
        self.assertEqual(c,before)


if __name__ == '__main__':
    unittest.main()
