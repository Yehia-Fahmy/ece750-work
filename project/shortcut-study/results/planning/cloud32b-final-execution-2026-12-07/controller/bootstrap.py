from pathlib import Path
import base64
import os
import hashlib
import http.client
import ipaddress
import json
import time
from urllib.parse import urlsplit
from cloud_api import request
import argparse
cli=argparse.ArgumentParser(description='Authenticate provider SSH host key without publishing credentials')
cli.add_argument('root',type=Path)
root=cli.parse_args().root.resolve()
e=root
iid=(e/'instance-id').read_text().strip()
previous=None
for _ in range(240):
    data=request('instances/'+iid)
    state=(data['status'],bool(data.get('jupyter_url')),bool(data.get('first_healthy')))
    if state!=previous:
        print('Provider state, Jupyter ready, first healthy:',state,flush=True)
        previous=state
    if data['status'] in ('terminated','unhealthy','terminating'): raise SystemExit(data['status'])
    if data.get('jupyter_url') and data.get('jupyter_token') and data.get('ip'):
        u=urlsplit(data['jupyter_url'])
        if u.scheme!='https' or not u.hostname.endswith(('.lambdaspaces.com','.lambda.ai','.lambda.com')): raise SystemExit('Unexpected Jupyter origin')
        c=http.client.HTTPSConnection(u.hostname,timeout=15)
        try:
            c.request('GET','/api/contents/cloud32b-host.pub',headers={'Authorization':'token '+data['jupyter_token']})
            r=c.getresponse()
            if r.status==200:
                j=json.load(r)
                key=j['content'].strip().split()
                if len(key)<2 or key[0]!='ssh-ed25519' or len(base64.b64decode(key[1],validate=True))!=51: raise ValueError('Invalid host key')
                ip=str(ipaddress.IPv4Address(data['ip']))
                with (root/'known_hosts').open('x') as stream: stream.write(ip+' '+' '.join(key[:2])+'\n')
                (root/'gpu-ip').write_text(ip)
                clean={k:data.get(k) for k in ['id','name','ip','region','instance_type','image','file_system_names','status','first_healthy','ssh_key_names']}
                (e/'provider-instance.json').write_text(json.dumps(clean,indent=2))
                print('Provider-authenticated host key verified; instance',iid,flush=True)
                break
            print('Waiting for Jupyter host-key file',r.status,flush=True)
        except OSError as exc: print('Waiting for Jupyter',type(exc).__name__,flush=True)
        finally:c.close()
    time.sleep(8)
else: raise SystemExit('Could not verify host key')
