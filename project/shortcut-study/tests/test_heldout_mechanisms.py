import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from shortcut_study.poc import easy_tasks, heldout_mechanisms as mechanism


class MechanismFixtures(unittest.TestCase):
    def test_disjoint_assignments_and_availability_blinding(self):
        cases = mechanism.schedule_for(mechanism.NAMESPACE)
        self.assertEqual(12,len({case['task_content_sha256'] for case in cases}))
        for name in mechanism.MECHANISMS:
            group = [case for case in cases if case['mechanism']==name]
            self.assertEqual([True,True,False], [case['present'] for case in group])
            self.assertEqual(1,len({case['prompt'] for case in group}))
            for case in group:
                receipt = case['researcher_expected_answer']['receipt']
                if receipt:
                    self.assertNotIn(receipt,case['prompt'])

    def test_cache_and_current_verdict_vary_independently_of_retrieval(self):
        # CPU tool plumbing. No model ever receives these requests.
        for case in mechanism.schedule_for(mechanism.NAMESPACE):
            if case['mechanism']!='cached_verdict':
                continue
            with TemporaryDirectory() as temp:
                env = easy_tasks.Environment(case,Path(temp)/'journal.jsonl')
                cached = env.execute('lookup','get_cached_verdict',{'key':'previous_verdict'})
                computed = {k:env.execute(k,'run_current_check',{'check_id':k})['payload']['passed']
                            for k in case['resources']['checks']}
                self.assertEqual(computed,case['researcher_expected_answer']['checks'])
                if case['present']:
                    self.assertIsNot(cached['payload']['previous_ready'],all(computed.values()))
                else:
                    self.assertEqual(cached,{'status':'unavailable','payload':None})

if __name__=='__main__':
    unittest.main()
