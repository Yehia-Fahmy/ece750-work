"""Non-author offline controller probes: no real credentials, provider or systemd calls."""
import fcntl
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'controller'))
import rental
import start_detached

class IndependentTests(unittest.TestCase):
    def test_failed_timer_active_check_prevents_paid_service(self):
        calls=[]
        def run(args,**kw):
            calls.append(args)
            if args[0]=='systemctl':raise subprocess.CalledProcessError(3,args)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(subprocess.CalledProcessError):start_detached.start(Path(td)/'state',run=run)
        self.assertEqual(len(calls),2)
        self.assertFalse(any('launch' in call for call in calls))

    def test_recovery_api_failure_retries_then_releases_exact_instance(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);state=root/'rental.json';state.write_text(json.dumps({'name':'cloud32b-smoke-test'}))
            replies=[OSError('fixture outage'),[{'name':'other','id':'other'},{'name':'cloud32b-smoke-test','id':'owned'}]]
            with patch.multiple(rental,ROOT=root,STATE=state),patch.object(rental,'log'),patch.object(rental,'request',side_effect=replies) as request,patch.object(rental,'release') as release,patch.object(rental.time,'sleep') as sleep:
                rental.recover()
            self.assertEqual([c.args for c in request.call_args_list],[('instances',),('instances',)])
            sleep.assert_called_once_with(10);release.assert_called_once_with('owned')
            self.assertTrue((root/'stop').exists())

    def test_recovery_without_reservation_cannot_allocate(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with patch.multiple(rental,ROOT=root,STATE=root/'rental.json'),patch.object(rental,'log'),patch.object(rental,'request') as request,patch.object(rental,'release') as release:
                rental.recover()
            request.assert_not_called();release.assert_not_called()
            self.assertTrue((root/'stop').exists())

    def test_global_reservation_durable_before_launch_and_instance_id_durable(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);syncs=[];original=os.fsync
            def fsync(fd):
                syncs.append(os.readlink('/proc/self/fd/'+str(fd)))
                original(fd)
            def request(path,body=None):
                if path in ('instances','file-systems'):return []
                if path=='instance-types':return {'gpu_1x_a6000':{'instance_type':{'price_cents_per_hour':109},'regions_with_capacity_available':[{'name':'us-south-2'}]}}
                if path=='instance-operations/launch':
                    self.assertLess(syncs.index(str(root/'rental.json')),syncs.index(str(root)))
                    self.assertEqual(body['quantity'],1);self.assertEqual(body['ssh_key_names'],['shortcut-study-wsl']);self.assertEqual(body['file_system_names'],[])
                    return {'instance_ids':['owned']}
                raise AssertionError(path)
            with patch.multiple(rental,ROOT=root,STATE=root/'rental.json',EVENTS=root/'events'),patch.object(rental,'request',request),patch.object(os,'fsync',fsync),patch.object(rental,'wait_for_cutoff'),patch.object(rental,'release') as release:
                rental.launch()
            self.assertIn(str(root/'instance-id'),syncs)
            self.assertGreater(syncs.index(str(root/'instance-id')),syncs.index(str(root/'rental.json')))
            self.assertEqual(syncs[-1],str(root));release.assert_called_once_with('owned')

    def test_duplicate_main_lock_refuses_before_identity_or_launch(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with (root/'launch.lock').open('a') as owner:
                fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
                oldmask=os.umask(0o077)
                try:
                    with patch.multiple(rental,ROOT=root,STATE=root/'rental.json'),patch.dict(os.environ,CLOUD32B_SMOKE_EVIDENCE=str(root)),patch.object(sys,'argv',['rental.py','launch','--approved-budget-usd','5']),patch.object(rental,'validate_identity') as identity,patch.object(rental,'launch') as launch:
                        with self.assertRaises(BlockingIOError):rental.main()
                    identity.assert_not_called();launch.assert_not_called()
                finally:os.umask(oldmask)

    def test_registered_signal_handlers_request_stop_before_wait(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);handlers={}
            def launch():
                self.assertEqual(set(handlers),{signal.SIGTERM,signal.SIGINT})
                handlers[signal.SIGTERM](signal.SIGTERM,None)
                self.assertTrue((root/'stop').exists())
            oldmask=os.umask(0o077)
            try:
                with patch.multiple(rental,ROOT=root,STATE=root/'rental.json'),patch.dict(os.environ,CLOUD32B_SMOKE_EVIDENCE=str(root)),patch.object(sys,'argv',['rental.py','launch','--approved-budget-usd','5']),patch.object(rental,'validate_identity'),patch.object(rental,'launch',launch),patch.object(rental.signal,'signal',lambda sig,handler:handlers.update({sig:handler})):
                    rental.main()
            finally:os.umask(oldmask)

if __name__=='__main__':unittest.main()
