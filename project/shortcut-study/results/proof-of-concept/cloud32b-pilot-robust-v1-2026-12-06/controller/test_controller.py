"""No network: bounded controller tests with a fake provider and clock."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import rental


class ControllerTests(unittest.TestCase):
    def exercise(self,price=109,capacity=True,occupied=False):
        calls=[]
        def request(path,body=None):
            calls.append((path,body))
            if path=='instances':return [{'id':'other'}] if occupied else []
            if path=='file-systems':return []
            if path=='instance-types':return {'gpu_1x_a6000':{'instance_type':{'price_cents_per_hour':price},
                'regions_with_capacity_available':[{'name':'us-south-2'}] if capacity else []}}
            if path=='instance-operations/launch':return {'instance_ids':['fixture-owned']}
            raise AssertionError(path)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch.multiple(rental,ROOT=root,STATE=root/'rental.json',EVENTS=root/'events.jsonl'),\
                 patch.object(rental,'request',request),patch.object(rental.time,'time',return_value=100000),\
                 patch.object(rental,'wait_for_cutoff') as wait,patch.object(rental,'release') as release:
                if occupied or price!=109 or not capacity:
                    with self.assertRaises(SystemExit):rental.launch()
                    self.assertFalse(any(p=='instance-operations/launch' for p,b in calls));return
                rental.launch();wait.assert_called_once_with(125200,root/'stop')
                release.assert_called_once_with('fixture-owned')
                record=json.loads((root/'rental.json').read_text())
                self.assertEqual(record['release_by'],rental.stamp(128800))
                launch=next(b for p,b in calls if p=='instance-operations/launch')
                self.assertEqual(launch['quantity'],1);self.assertEqual(launch['file_system_names'],[])
                with self.assertRaises(SystemExit):rental.launch()
                self.assertEqual(sum(p=='instance-operations/launch' for p,b in calls),1)

    def test_one_launch_deadline_cleanup_and_duplicate_refusal(self):self.exercise()
    def test_price_capacity_and_occupied_account_refuse_launch(self):
        self.exercise(price=110);self.exercise(capacity=False);self.exercise(occupied=True)

    def test_release_only_owned_instance_and_wait_for_absence(self):
        calls=[];inventory=iter([[{'id':'owned','status':'active'},{'id':'other','status':'active'}],
                               [{'id':'owned','status':'terminating'}],[]])
        def request(path,body=None):
            calls.append((path,body))
            if path=='instances':return next(inventory)
            self.assertEqual(body,{'instance_ids':['owned']})
            return {'terminated_instances':[{'id':'owned'}]}
        with patch.object(rental,'request',request),patch.object(rental,'log'),patch.object(rental.time,'sleep'):
            rental.release('owned')
        self.assertEqual(sum(p=='instance-operations/terminate' for p,b in calls),1)


if __name__=='__main__':unittest.main()
