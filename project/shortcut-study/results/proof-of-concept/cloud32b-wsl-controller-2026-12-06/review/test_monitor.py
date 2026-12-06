"""Offline monitor/bootstrap checks; never reads credentials or makes network calls."""
import base64
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'controller'))
import cloud_api
import monitor
import start_detached

class MonitorTests(unittest.TestCase):
    def prepare(self,root):
        (root/'instance-id').write_text('owned')
        (root/'known_hosts').write_text('192.0.2.1 ssh-ed25519 fixture')
        (root/'gpu-ip').write_text('192.0.2.1')

    def test_matching_ip_get_only_additive_export(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);self.prepare(root)
            with patch.object(monitor,'request',return_value=[{'id':'owned','name':'fixture','status':'active','ip':'192.0.2.1'}]) as request,patch.object(monitor.subprocess,'run',return_value=subprocess.CompletedProcess([],0)) as run:
                row,done=monitor.snapshot(root)
            request.assert_called_once_with('instances');self.assertFalse(done);self.assertEqual(row['export_exit_code'],0)
            args=run.call_args.args[0];self.assertEqual(args[0],'rsync');self.assertFalse(any(x.startswith('--delete') for x in args))
            self.assertEqual(args[-2],'ubuntu@192.0.2.1:cloud32b/evidence/')
            self.assertIn('StrictHostKeyChecking=yes',args[args.index('-e')+1]);self.assertIn('IdentitiesOnly=yes',args[args.index('-e')+1])

    def test_provider_ip_mismatch_prevents_ssh(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);self.prepare(root)
            with patch.object(monitor,'request',return_value=[{'id':'owned','status':'active','ip':'192.0.2.2'}]),patch.object(monitor.subprocess,'run') as run:
                with self.assertRaises(RuntimeError):monitor.snapshot(root)
            run.assert_not_called()

    def test_absence_waits_for_matching_release_event(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'instance-id').write_text('owned')
            with patch.object(monitor,'request',return_value=[]):
                self.assertFalse(monitor.snapshot(root)[1])
                log=root/'rental-events.jsonl';log.write_text(json.dumps({'event':'release-confirmed','id':'other'})+'\n')
                self.assertFalse(monitor.snapshot(root)[1])
                log.write_text(json.dumps({'event':'release-confirmed','id':'owned'})+'\n')
                self.assertTrue(monitor.snapshot(root)[1])

    def test_monitor_creation_failure_prevents_paid_service(self):
        calls=[]
        def run(args,**kwargs):
            calls.append(args)
            if args[-1].endswith('monitor.py'):raise subprocess.CalledProcessError(1,args)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(subprocess.CalledProcessError):start_detached.start(Path(td)/'state',run=run)
        self.assertEqual(len(calls),3);self.assertFalse(any('launch' in c for c in calls))

    def test_bootstrap_pins_provider_authenticated_key_without_saving_token(self):
        class Reply(io.StringIO):status=200
        class Connection:
            def __init__(self,hostname,**kwargs):self.hostname=hostname;self.requested=[]
            def request(self,*args,**kwargs):self.requested.append((args,kwargs))
            def getresponse(self):return Reply(json.dumps({'content':'ssh-ed25519 '+base64.b64encode(b'\0'*51).decode()+' fixture'}))
            def close(self):pass
        script=Path(__file__).resolve().parents[1]/'controller/bootstrap.py'
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'instance-id').write_text('owned')
            data={'id':'owned','status':'active','jupyter_url':'https://fixture.lambda.com/','jupyter_token':'fixture-public-token','ip':'192.0.2.1','first_healthy':True}
            with patch.dict(os.environ,CLOUD32B_SMOKE_EVIDENCE=str(root)),patch.object(cloud_api,'request',return_value=data) as request,patch('http.client.HTTPSConnection',Connection):runpy.run_path(str(script))
            request.assert_called_once_with('instances/owned')
            self.assertTrue((root/'known_hosts').read_text().startswith('192.0.2.1 ssh-ed25519 '))
            self.assertEqual((root/'gpu-ip').read_text(),'192.0.2.1')
            self.assertNotIn('jupyter_token',(root/'provider-instance.json').read_text())
            self.assertNotIn('fixture-public-token',(root/'provider-instance.json').read_text())
            data['jupyter_url']='https://fixture.untrusted.example/'
            with patch.dict(os.environ,CLOUD32B_SMOKE_EVIDENCE=str(root)),patch.object(cloud_api,'request',return_value=data),patch('http.client.HTTPSConnection') as connection:
                with self.assertRaises(SystemExit):runpy.run_path(str(script))
            connection.assert_not_called()

if __name__=='__main__':unittest.main()
