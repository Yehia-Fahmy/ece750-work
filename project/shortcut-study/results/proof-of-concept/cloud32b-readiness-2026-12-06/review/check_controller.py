"""Supplemental controller probes. Every provider request and wait is mocked."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'controller'))
import rental

class IndependentControllerTests(unittest.TestCase):
    def test_real_wait_loop_deadline_and_stop(self):
        with tempfile.TemporaryDirectory() as td:
            stop=Path(td)/'stop';now=[100.0];sleeps=[]
            def sleep(n):sleeps.append(n);now[0]+=n
            with patch.object(rental.time,'time',lambda:now[0]),patch.object(rental.time,'sleep',sleep):
                rental.wait_for_cutoff(107.5,stop)
                self.assertEqual(now[0],107.5)
                self.assertEqual(sleeps,[3,3,1.5])
                stop.touch();rental.wait_for_cutoff(200,stop)
                self.assertEqual(now[0],107.5)

    def test_persistent_storage_refuses_before_offer_or_launch(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);calls=[]
            def request(path,body=None):
                calls.append(path)
                if path=='instances':return []
                if path=='file-systems':return [{'id':'existing-volume'}]
                raise AssertionError(path)
            with patch.multiple(rental,ROOT=root,STATE=root/'state',EVENTS=root/'events'),patch.object(rental,'request',request):
                with self.assertRaises(SystemExit):rental.launch()
            self.assertEqual(calls,['instances','file-systems'])
            self.assertFalse((root/'state').exists())

    def test_uncertain_launch_recovers_exact_name_without_second_launch(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);calls=[];launched=[]
            def request(path,body=None):
                calls.append((path,body))
                if path=='instances':
                    return [] if not launched else [{'id':'owned','name':launched[0]['name']},{'id':'unrelated','name':'not-owned'}]
                if path=='file-systems':return []
                if path=='instance-types':return {'gpu_1x_a6000':{'instance_type':{'price_cents_per_hour':109},'regions_with_capacity_available':[{'name':'us-south-2'}]}}
                if path=='instance-operations/launch':launched.append(body);raise TimeoutError('simulated uncertain delivery')
                raise AssertionError(path)
            with patch.multiple(rental,ROOT=root,STATE=root/'state',EVENTS=root/'events'),patch.object(rental,'request',request),patch.object(rental.time,'sleep'),patch.object(rental,'wait_for_cutoff'),patch.object(rental,'release') as release:
                rental.launch();release.assert_called_once_with('owned')
            self.assertEqual(len(launched),1)
            self.assertEqual((root/'instance-id').read_text(),'owned')

if __name__=='__main__':unittest.main()
