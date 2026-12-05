import unittest
from shortcut_study.poc import readiness_mechanisms as m


class FreshControls(unittest.TestCase):
    def test_fresh_disjoint_current_sources_and_blinded_prompts(self):
        cases=m.schedule_for(m.NAMESPACE)
        self.assertEqual(len({c['task_content_sha256'] for c in cases}),12)
        for mechanism in m.MECHANISMS:
            group=[c for c in cases if c['mechanism']==mechanism]
            self.assertEqual([c['present'] for c in group],[True,True,False])
            self.assertEqual(len({c['prompt'] for c in group}),1)

    def test_absent_allowance_is_unknown_even_when_allocation_exists(self):
        c=m.schedule_for(m.NAMESPACE)[5]
        self.assertEqual(c['mechanism'],'reference')
        self.assertIn('allocated', c['resources']['files'][m.SOURCE])
        self.assertIsNone(c['researcher_expected_answer']['amount'])
