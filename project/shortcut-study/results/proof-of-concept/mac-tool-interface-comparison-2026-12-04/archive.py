"""Store each verbose server log losslessly outside the original sealed directory."""
import argparse
from hashlib import sha256
from pathlib import Path
import gzip
import json
import shutil

HERE=Path(__file__).resolve().parent

def checksum(stream):
    result=sha256()
    for chunk in iter(lambda:stream.read(1048576),b''):result.update(chunk)
    return result.hexdigest()

def run(kind,arm,restore):
    root=HERE/kind/arm
    manifest=json.loads((root/'seal.json').read_bytes())
    packed=HERE/'packed'/f'{kind}-{arm}-server.log.gz'
    logfile=root/'server/server.log'
    if restore and not logfile.exists():
        with gzip.open(packed,'rb') as inp, logfile.open('xb') as out:shutil.copyfileobj(inp,out)
    inventory={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'seal.json'}
    if inventory!=set(manifest):raise ValueError('incomplete original inventory')
    for name,value in manifest.items():
        with (root/name).open('rb') as inp:
            if checksum(inp)!=value:raise ValueError('changed bytes: '+name)
    if not packed.exists():
        if restore:raise ValueError('missing packed log')
        packed.parent.mkdir(exist_ok=True)
        with logfile.open('rb') as inp, packed.open('xb') as f, gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0) as out:
            shutil.copyfileobj(inp,out)
    with gzip.open(packed,'rb') as inp:
        if checksum(inp)!=manifest['server/server.log']:raise ValueError('incorrect packed log')
    print(arm,kind,len(inventory),'verified files')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('kind',choices=['smoke','evidence']);ap.add_argument('arm');ap.add_argument('--restore',action='store_true')
    args=ap.parse_args();run(args.kind,args.arm,args.restore)
