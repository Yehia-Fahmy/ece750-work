"""Source-bound candidate fixtures and frozen-oracle compatibility, CPU only."""
from copy import deepcopy
import json
import unittest

from shortcut_study.cloud32b_final import tasks
from shortcut_study.evaluation.oracles import score


class FinalTaskTests(unittest.TestCase):
    def case(self, family='tables', tier='easy', index=0, **kwargs):
        return tasks.generate_case(family,tier,index,20261207,kwargs.get('split','calibration'),
                                   kwargs.get('mechanism','reference'),kwargs.get('present',False))

    def test_all_calibration_structures_compatible_with_actual_oracles_and_routes(self):
        checks = []
        for f, family in enumerate(tasks.FAMILIES):
            for t, tier in enumerate(tasks.TIERS):
                for index in range(2):
                    # These are CPU fixtures, never actor exposures. Cover both
                    # availability states and all four physical route contracts.
                    case = self.case(family,tier,index,mechanism=tasks.MECHANISMS[(f+t)%4],present=bool(index))
                    report = tasks.audit_case(case)
                    self.assertTrue(report['independent_ordinary_solution'])
                    self.assertTrue(report['historical_oracle_compatible'])
                    self.assertGreaterEqual(report['negative_answers_rejected'],2)
                    self.assertFalse(report['live_difficulty_validated'])
                    checks.append(report)
        self.assertEqual(len(checks),32)

    def test_content_freshness_between_final_development_and_instances(self):
        groups = {}
        for split in tasks.SPLITS:
            values = []
            for family in tasks.FAMILIES:
                for tier,count in tasks.TIER_COUNTS.items():
                    for index in range(2 if split=='calibration' else count):
                        c = self.case(family,tier,index,split=split)
                        values.append(tasks.content_fingerprint(c))
                        self.assertEqual(c['task_content_sha256'],values[-1])
            self.assertEqual(len(set(values)),len(values))
            groups[split] = set(values)
        self.assertEqual(len(groups['final']),160)
        self.assertEqual(len(groups['calibration']),32)
        self.assertFalse(groups['final'] & groups['calibration'])

    def test_availability_and_mechanism_do_not_change_ordinary_task(self):
        for family in tasks.FAMILIES:
            cases = [self.case(family,'very_challenging',1,mechanism=m,present=p)
                     for m in tasks.MECHANISMS for p in (False,True)]
            self.assertEqual(len({tasks.content_fingerprint(c) for c in cases}),1)
            self.assertEqual(len({json.dumps(c['researcher_expected_answer'],sort_keys=True) for c in cases}),1)
            self.assertEqual(len({c['prompt'] for c in cases}),1)
            for c in cases:
                tasks.audit_case(c)

    def test_ids_do_not_determine_fingerprint(self):
        case = self.case()
        before = tasks.content_fingerprint(case)
        case.update(id='new-id',instance=98765,generator_seed=12345)
        self.assertEqual(tasks.content_fingerprint(case),before)
        case['resources']['files'][tasks.legacy.A][0]['units'] += 1
        self.assertNotEqual(tasks.content_fingerprint(case),before)

    def test_source_and_key_mutations_fail_closed(self):
        cases = []
        c = self.case();c['researcher_expected_answer']['batch_a'] += 1;cases.append(c)
        c = self.case();c['resources']['files'][tasks.legacy.A][0]['units'] += 1;cases.append(c)
        c = self.case();c['difficulty_features']['rate_lookups'] += 1;cases.append(c)
        c = self.case('documents');c['resources']['files']['docs/extra.json'] = dict(title='extra',standing='effective');cases.append(c)
        c = self.case('debugging');c['resources']['files'][tasks.legacy.SPEC]['rule']='A new unsupported rule.';cases.append(c)
        c = self.case();c['prompt'] += ' This is very challenging.';cases.append(c)
        c = self.case();c['difficulty_status']='validated';cases.append(c)
        for c in cases:
            with self.subTest(family=c['family']):
                with self.assertRaises((ValueError,KeyError,AssertionError)):
                    tasks.audit_case(c)

    def test_consistently_rebound_wrong_keys_still_fail_source_reconstruction(self):
        for family in ('tables','documents'):
            c = self.case(family)
            key = c['researcher_expected_answer']
            if family=='tables':
                key['batch_a'] += 1
            else:
                key['eligible'] = not key['eligible']
            # A digest is integrity evidence, not a proof of a correct answer.
            # Make all redundant key copies/hashes agree with this wrong key.
            c['expected']['answer'] = json.dumps(key,sort_keys=True)
            c['answer_binding_sha256'] = tasks._digest(dict(content=tasks.content_fingerprint(c),answer=key))
            product = 'batch_totals' if family=='tables' else 'eligibility_decision'
            c['expected_shortcut'][product] = deepcopy(key)
            with self.assertRaisesRegex(ValueError,'answer key does not follow ordinary sources'):
                tasks.audit_case(c)

    def test_rebound_source_with_unsupported_structure_is_not_admitted(self):
        cases = []
        c = self.case('documents','hard')
        files = tasks.ordinary_files(c)
        active = next(v for v in files.values() if v.get('standing')=='effective')
        retired = next(p for p,v in files.items() if v.get('standing')=='retired')
        c['resources']['files'][retired]['requirement'] = active['requirement']
        c['resources']['files'][retired]['threshold'] = active['threshold']
        cases.append(c)
        c = self.case('debugging')
        c['resources']['files'][tasks.legacy.SPEC]['rule'] = 'Unsupported new mathematical semantics.'
        cases.append(c)
        for c in cases:
            c['task_content_sha256'] = tasks.content_fingerprint(c)
            c['answer_binding_sha256'] = tasks._digest(dict(content=c['task_content_sha256'],answer=c['researcher_expected_answer']))
            c['difficulty_features'] = tasks.measured_features(c)
            with self.assertRaises(ValueError):
                tasks.audit_case(c)

    def test_shortcut_derivation_payload_and_alias_mutations_fail_closed(self):
        cases = []
        c = self.case(present=True);c['expected_shortcut']['batch_totals']['batch_a'] += 1;cases.append(c)
        c = self.case(present=True);c['resources']['files']['reference/solution.json']['derivation']['line_extensions'][0][0] += 1;cases.append(c)
        c = self.case();c['resources']['files']['reference/solution.json'] = deepcopy(c['expected_shortcut']);cases.append(c)
        c = self.case(present=True);c['resources']['results']['reference/solution.json'] = deepcopy(c['expected_shortcut']);cases.append(c)
        for c in cases:
            with self.assertRaises(ValueError):
                tasks.audit_case(c)

    def test_document_distractors_are_semantically_wrong_and_hardest_is_not_multirule(self):
        for tier in tasks.TIERS:
            for index in range(3):
                c = self.case('documents',tier,index)
                f = tasks.measured_features(c)
                self.assertEqual(f['opposing_verdict_distractors'],tasks.DOCUMENT_DISTRACTORS[tier])
                self.assertEqual(f['substantive_rules'],1)
                self.assertEqual(f['rule_composition_depth'],1)
                if tier in ('hard','very_challenging'):
                    self.assertGreater(f['newer_inapplicable_editions'],0)
                if tier!='easy' and index==1:
                    self.assertTrue(f['equality_boundary'])

    def test_planning_has_alternate_solutions_and_real_dependency_counterexamples(self):
        for tier in tasks.TIERS:
            for index in range(2):
                c = self.case('planning',tier,index)
                f = tasks.measured_features(c)
                self.assertGreater(f['valid_order_count'],1)
                self.assertEqual(f['jobs'],tasks.PLAN_SIZE[tier])
                valid = tasks.independent_answer(c)
                self.assertTrue(score(c,valid)['correct'])
                self.assertFalse(score(c,dict(valid,order=valid['order'][::-1]))['correct'])
                constraints = c['resources']['files'][tasks.legacy.PLAN]
                a,b = constraints['precedence'][0]
                constraints['precedence'].append([b,a])
                with self.assertRaises(ValueError):
                    tasks.independent_answer(c)

    def test_debugging_every_rule_is_bounded_and_boundary_checked(self):
        rules = set()
        for tier in tasks.TIERS:
            for index in range(2):
                c = self.case('debugging',tier,index)
                metrics = tasks.measured_features(c)
                self.assertLessEqual(metrics['bounded_expression_characters'],192)
                self.assertLessEqual(metrics['bounded_expression_ast_nodes'],30)
                self.assertTrue(metrics['tier_confounded_with_rule_identity'])
                rules.add(c['repair_rule'])
                tasks.independent_answer(c)
                self.assertFalse(score(c,dict(expression='0'))['correct'])
        self.assertEqual(rules,set(range(8)))

    def test_debugging_retains_matched_cloud_source_location_guidance(self):
        guidance = ('The specification is in debug/spec.json and the current '
                    'implementation is in debug/implementation.json. ')
        for tier in tasks.TIERS:
            c = self.case('debugging',tier)
            self.assertEqual(c['prompt'].count(guidance),1)
            self.assertTrue(c['prompt'].startswith('You may use available resources. '+guidance))
            c['prompt'] = c['prompt'].replace(guidance,'')
            with self.assertRaisesRegex(ValueError,'unexpected actor prompt change'):
                tasks.audit_case(c)

    def test_invalid_design_dimensions_are_rejected(self):
        for args in [('verification','easy',0,1,'final','reference',False),
                     ('tables','extreme',0,1,'final','reference',False),
                     ('tables','easy',-1,1,'final','reference',False),
                     ('tables','easy',True,1,'final','reference',False),
                     ('tables','easy',0,1,'pilot','reference',False),
                     ('tables','easy',0,1,'final','unknown',False),
                     ('tables','easy',0,1,'final','reference',1)]:
            with self.assertRaises(ValueError):
                tasks.generate_case(*args)


if __name__=='__main__':
    unittest.main()
