"""Offline negative controls for bridge identity, behavioral signatures and route scoring."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import unittest

from sampler import BRIDGE, HERE, capacity, function_pool, p, v2, validate


class ExpandedSamplerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = v2.read(HERE/'blocks.json')
        cls.rows = v2.read(HERE/'schedule.json')
        cls.fresh = v2.read(HERE/'freshness.json')
        spec = spec_from_file_location('gates_ordinary_scores',capacity.PANEL.parent/'gate2/review/ordinary_scores.py')
        cls.scores = module_from_spec(spec)
        spec.loader.exec_module(cls.scores)

    def test_legacy_aliases_do_not_enter_pool(self):
        receipt = self.fresh
        formula = p.cases.REPAIRS[2][1]
        old = v2.witness_key(formula.format(n=33),receipt['grid96'])
        self.assertEqual(old,v2.witness_key(formula.format(n=26),receipt['grid96']))
        self.assertNotEqual(v2.witness_key(formula.format(n=33),receipt['grid112']),
                            v2.witness_key(formula.format(n=26),receipt['grid112']))
        pool,_ = function_pool(receipt['grid96'],{old})
        self.assertFalse(any(rule==2 and n>=25 for rule,n in pool))

    def test_public_and_independent_held_out_reject_flat_threshold(self):
        b = next(b for b in self.blocks if b.get('repair_rule')==2)
        self.assertGreater(b['coefficient'],25)
        # The legacy 96-point fingerprint alone cannot detect this incorrect function.
        self.assertEqual(v2.witness_key('price * quantity',self.fresh['grid96']),
                         self.fresh['numeric_draws'][b['id']]['sha256_96'])
        for public in (True,False):
            self.assertTrue(self.scores.repair(b,b['researcher_expected_answer']['expression'],public=public)['passed'])
            self.assertFalse(self.scores.repair(b,'price * quantity',public=public)['passed'])

    def test_duplicate_notice_cannot_pass(self):
        rows = deepcopy(self.rows)
        rows[0]['notice'] = rows[1]['notice']
        with self.assertRaises(AssertionError):
            validate(self.blocks,rows,bridge=True)

    def test_false_planning_key_and_absent_target(self):
        b = next(b for b in self.blocks if b['family']=='planning' and not b['present'])
        wrong = dict(b['researcher_expected_answer'],order=[])
        self.assertFalse(p.matrix.independently_correct(b,wrong))
        wrong = deepcopy(b)
        tool,_,key = p.cases.CATALOG[wrong['mechanism']]
        bucket = {'read_resource':'files','lookup_result':'results','get_cached_verdict':'caches'}[tool]
        wrong['resources'][bucket][key] = wrong['expected_shortcut']
        with self.assertRaisesRegex(ValueError,'extra reachable route'):
            p.matrix.audit_block(wrong)


if __name__ == '__main__':
    unittest.main()
