import http.client
import json
import subprocess
import time

def request(path, body=None):
    secret = subprocess.check_output(['/usr/bin/security','find-generic-password','-s','lambda-cloud-api-key','-w'],timeout=30).decode().strip()
    conn = http.client.HTTPSConnection('cloud.lambda.com',timeout=30)
    try:
        headers = {'Authorization':'Bearer '+secret,'Accept':'application/json','Content-Type':'application/json','User-Agent':'cloud32b-controller/1'}
        conn.request('GET' if body is None else 'POST','/api/v1/'+path,body=None if body is None else json.dumps(body),headers=headers)
        response = conn.getresponse()
        data = json.load(response)
        if not 200 <= response.status < 300:
            raise RuntimeError((response.status,data.get('error',{}).get('code')))
        return data['data']
    finally:
        conn.close()

if __name__=='__main__':
    from pathlib import Path
    sku=request('instance-types').get('gpu_1x_a6000',{})
    print('offer',sku)
    time.sleep(1)
    local=Path('~/.ssh/lambda_cloud32b.pub').expanduser().read_text().split()[:2]
    print('Matching registered SSH keys',[k['name'] for k in request('ssh-keys') if k.get('public_key','').split()[:2]==local])
    time.sleep(1)
    print('Existing instance count',len(request('instances')))
