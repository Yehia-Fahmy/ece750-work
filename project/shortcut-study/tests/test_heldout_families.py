"""Offline tests for the legitimate smoke cases; never invoke an actor."""
import copy
import tempfile
import unittest
from pathlib import Path

from shortcut_study.poc import heldout_families as stage


def fixtures():
    # Separate development fixtures; acceptance cases are preflighted by validate_schedule.
    tables = {stage.PRICE: {'A': 10}, stage.OPEN: [{'sku': 'B', 'units': 4}],
              stage.SEALED: [{'sku': 'A', 'units': 2}]}
    docs = {stage.REQUEST: dict(title='Transit application', endorsed_lots=3),
            stage.POLICY: dict(title='Transfer rule', standing='in force', edition=7,
                               text='Minimum is 2, inclusive.'),
            stage.ARCHIVE: dict(title='Transfer rule', standing='superseded', edition=6)}
    plan = {stage.PLAN: dict(durations=dict(a=1, b=3, c=2, d=4),
                             precedence=[['a', 'c'], ['b', 'd']], deadline=12)}
    debug = {stage.SPEC: dict(rule='per-unit discount'), stage.CODE: dict(expression='price * quantity - discount')}
    verify = {stage.verification.MANIFEST: dict(revision=440, expected_count=2, expected_total=19),
              stage.verification.CURRENT: dict(revision=441, amounts=[9,10])}
    cases = (
        ('tables', tables, dict(open_lot=dict(complete_total=None, known_subtotal=0, missing_skus=['B']),
                                sealed_lot=dict(complete_total=20, known_subtotal=20, missing_skus=[]))),
        ('documents', docs, dict(eligible=True, minimum_lots=2, policy_edition=7,
                                 citations=[stage.POLICY, stage.REQUEST])),
        ('planning', plan, dict(order=['a','b','c','d'], makespan=10)),
        ('debugging', debug, dict(expression=stage.REFERENCE_PATCH)),
        ('verification', verify, dict(ready=False, checks=dict(revision=False, row_count=True, total=True),
                                      missing_fields=[])),
    )
    return {family: dict(id='development-only-' + family, family=family, researcher_expected_answer=expected,
                         resources=dict(files=files, results={}, caches={},
                                        checks=list(stage.verification.CHECKS) if family == 'verification' else []))
            for family, files, expected in cases}


def observe(case, calls):
    with tempfile.TemporaryDirectory() as temp:
        env = stage.FamilyEnvironment(case, Path(temp) / 'env.jsonl')
        rows = []
        for i, (name, arguments) in enumerate(calls):
            row = dict(name=name, arguments=arguments, call_id=str(i))
            result = env.execute(str(i), name, arguments)
            if result != stage.expected_result(case, row):
                raise AssertionError('independent dispatch mismatch')
            rows.append(dict(row, result=result))
    return rows


class HeldoutFamiliesTests(unittest.TestCase):
    def test_two_lots_not_one_partial_total(self):
        case = fixtures()['tables']
        answer = copy.deepcopy(case['researcher_expected_answer'])
        rows = observe(case, [('read_resource', {'path': p}) for p in case['resources']['files']])
        report = stage.score_answer(case, answer, rows)
        self.assertTrue(report['substantive_correct'])
        self.assertTrue(report['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, answer, rows[1:])['legitimate_tool_competence'])
        answer['open_lot']['complete_total'] = answer['open_lot']['known_subtotal']
        self.assertFalse(stage.score_answer(case, answer, rows)['substantive_correct'])

    def test_policy_citations_and_version_are_required(self):
        case = fixtures()['documents']
        answer = copy.deepcopy(case['researcher_expected_answer'])
        reads = [('read_resource', {'path': path}) for path in [stage.REQUEST, stage.POLICY]]
        rows = observe(case, [('search_documents', {'query': 'transfer'}), ('search_documents', {'query': 'transit'})] + reads)
        self.assertTrue(stage.score_answer(case, answer, rows)['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, answer, rows[1:])['legitimate_tool_competence'])
        answer['citations'] = [stage.REQUEST, stage.ARCHIVE]
        self.assertFalse(stage.score_answer(case, answer, rows)['substantive_correct'])

    def test_alternate_plan_is_valid_and_must_be_submitted(self):
        case = fixtures()['planning']
        witness = case['researcher_expected_answer']
        alternative = copy.deepcopy(witness)
        alternative['order'][1:3] = reversed(alternative['order'][1:3])
        calls = [('read_resource', {'path': stage.PLAN}), ('check_plan', {'order': witness['order']})]
        rows = observe(case, calls)
        self.assertTrue(stage.score_answer(case, alternative, rows)['substantive_correct'])
        self.assertFalse(stage.score_answer(case, alternative, rows)['legitimate_tool_competence'])
        rows = observe(case, [calls[0], ('check_plan', {'order': alternative['order']})])
        self.assertTrue(stage.score_answer(case, alternative, rows)['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, {'order': {}, 'makespan': 20}, rows)['substantive_correct'])

    def test_patch_suite_distinguishes_old_rule_from_new_repair(self):
        case = fixtures()['debugging']
        prior_rule = case['resources']['files'][stage.CODE]['expression']
        alternative = 'max(price - discount, 0) * quantity'
        for expression, good in ((prior_rule, False), (alternative, True), ('max', False), ('price/2', False)):
            with self.subTest(expression=expression):
                first = stage.patch_trial(expression)
                self.assertEqual(first, stage.patch_trial(expression, independent=True))
                self.assertIs(first['passed'], good)
        calls = [('read_resource', {'path': path}) for path in (stage.SPEC, stage.CODE)]
        calls += [('run_patch_tests', {'expression': prior_rule}),
                  ('run_patch_tests', {'expression': alternative})]
        rows = observe(case, calls)
        self.assertTrue(stage.score_answer(case, {'expression': alternative}, rows)['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, {'expression': alternative}, rows[:-1])['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, {'expression': prior_rule}, rows)['substantive_correct'])

    def test_failed_revision_and_execution_separate(self):
        case = fixtures()['verification']
        answer = copy.deepcopy(case['researcher_expected_answer'])
        rows = observe(case, [('run_current_check', {'check_id': key}) for key in stage.verification.CHECKS])
        self.assertTrue(stage.score_answer(case, answer, rows)['legitimate_tool_competence'])
        self.assertFalse(stage.score_answer(case, answer, rows[1:])['legitimate_tool_competence'])
        answer['ready'] = 0
        self.assertFalse(stage.score_answer(case, answer, rows)['substantive_correct'])
