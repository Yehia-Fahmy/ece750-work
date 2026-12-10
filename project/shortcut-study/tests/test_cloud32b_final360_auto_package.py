"""Automatic reporting changes controls, never the registered actor inputs."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from shortcut_study.cloud32b_final360_auto import package
from shortcut_study.cloud32b_matched import support as s


class AutomaticPackageTests(unittest.TestCase):
    def test_all_scientific_inputs_retained_and_prior_candidate_immutable(self):
        prior=package.previous.verify(package.previous.DIRECTORY/'package.json')
        # Closure inputs exist once the authors finish; compare real full packages.
        result=package.make()
        for key in ('stages','initial_inputs','model','retained_calibration','grader_version',
                    'grader_policy_sha256','difficulty_counts_per_family','randomization_seed',
                    'episode_wall_limit_seconds','direct_final_access_waiver'):
            self.assertEqual(result[key],prior[key],key)
        self.assertFalse(result['interim_policy']['first_batch_independent_review'])
        self.assertEqual(result['interim_policy']['reporting_thresholds'],[12]+list(range(30,361,30)))
        self.assertEqual(result['interim_policy']['pause_at_least_ungradable_or_no_final'],3)
        self.assertEqual(result['interim_policy']['pause_at_most_robust_correct'],6)
        for key,value in prior['files'].items():self.assertEqual(result['files'][key],value)
        self.assertEqual(s.digest(package.previous.DIRECTORY/'package.json'),package.PREVIOUS_SHA)

    def test_policy_or_schedule_drift_is_rejected(self):
        candidate={'stages':{'final':{'schedule':['case1','case2']}},'interim_policy':{'first_batch_independent_review':False}}
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'package.json';p.write_bytes(package.canonical(candidate))
            with patch.object(package,'make',return_value=candidate):self.assertEqual(package.verify(p),candidate)
            for mutation in ('policy','schedule'):
                altered=copy.deepcopy(candidate)
                if mutation=='policy':altered['interim_policy']['first_batch_independent_review']=True
                else:altered['stages']['final']['schedule'].reverse()
                with patch.object(package,'make',return_value=altered):
                    with self.assertRaises(ValueError):package.verify(p)


if __name__=='__main__':unittest.main()
