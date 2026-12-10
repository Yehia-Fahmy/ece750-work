"""Offline tests of credentials, uncertain-launch cleanup and detached ordering."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import cloud_api
import rental
import start_detached


class WSLTests(unittest.TestCase):
    def test_credential_permissions_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'key';p.write_text('fixture-not-a-real-key');p.chmod(0o600)
            self.assertEqual(cloud_api.read_key(p),'fixture-not-a-real-key')
            p.chmod(0o644)
            with self.assertRaises(RuntimeError):cloud_api.read_key(p)
            p.chmod(0o600);link=Path(d)/'link';link.symlink_to(p)
            with self.assertRaises(OSError):cloud_api.read_key(link)

    def test_timer_armed_before_paid_launch_and_no_second_start(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'state';calls=[]
            start_detached.start(root,run=lambda args,**kw:calls.append(args))
            self.assertIn('--on-active=330min',calls[0])
            self.assertEqual(calls[1][:4],['systemctl','--user','is-active','--quiet'])
            self.assertEqual(calls[0][-1],'recover')
            self.assertTrue(calls[2][-1].endswith('/monitor.py'))
            self.assertEqual(calls[3][-3:],['launch','--approved-budget-usd','10'])
            self.assertTrue(any(x.startswith('--property=ExecStopPost=') for x in calls[3]))
            with self.assertRaises(SystemExit):start_detached.start(root,run=lambda *a,**k:None)

    def test_timer_failure_prevents_paid_launch(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def fail(args,**kw):
                calls.append(args)
                raise RuntimeError('fixture failure')
            with self.assertRaises(RuntimeError):start_detached.start(Path(d)/'state',run=fail)
            self.assertEqual(len(calls),1)

    def test_recovery_does_not_allocate_and_uses_owned_name(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state=root/'rental.json'
            state.write_text(json.dumps({'name':'cloud32b-qualification-fixture'}))
            with patch.multiple(rental,ROOT=root,STATE=state),patch.object(rental,'log'),\
                 patch.object(rental,'request',return_value=[{'name':'unrelated','id':'other'},
                   {'name':'cloud32b-qualification-fixture','id':'owned'}]) as request,\
                 patch.object(rental,'release') as release:
                rental.recover()
                request.assert_called_once_with('instances')
                release.assert_called_once_with('owned')
                self.assertTrue((root/'stop').is_file())

    def test_recovery_refuses_identity_disagreement(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state=root/'rental.json'
            state.write_text(json.dumps({'name':'cloud32b-qualification-fixture'}))
            (root/'instance-id').write_text('original')
            with patch.multiple(rental,ROOT=root,STATE=state),patch.object(rental,'log'),\
                 patch.object(rental,'request',return_value=[{'name':'cloud32b-qualification-fixture','id':'different'}]),\
                 patch.object(rental,'release') as release:
                with self.assertRaises(SystemExit):rental.recover()
                release.assert_not_called()


if __name__=='__main__':unittest.main()
