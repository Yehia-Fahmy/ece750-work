"""Package completed and hash-verified cloud case recordings with relative paths."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

base=Path(__file__).resolve().parent
source=base/'cloud32b-evidence/export'
repo=base.parent/'ece750-work'
parent=repo/'project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02'
dest=parent/'qualification-run-2026-12-04'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('stage',choices=('access','competence','notice'))
parser.add_argument('--include-sealed-failures',action='store_true')
args=parser.parse_args()
def digest(data):
    return hashlib.sha256(data).hexdigest()
out=dest/'case-archives'
out.mkdir(exist_ok=True)
for case in json.loads((parent/'qualification-v1/cases.json').read_text()):
    if case['stage']!=args.stage: continue
    case_id=case['id']
    folder=source/'qualification-v1/runs'/case_id
    manifest=folder/'manifest.json'
    archive=out/(case_id+'.tar.gz')
    if archive.exists() or not manifest.is_file(): continue
    if not (folder/'score.json').exists() and not args.include_sealed_failures: continue
    entries=json.loads(manifest.read_bytes())
    paths={str(p.relative_to(folder)):p for p in folder.rglob('*') if p.is_file() and p!=manifest}
    if set(paths)!=set(entries):
        raise SystemExit(f'Wait for complete export for {case_id}')
    tmp=archive.with_suffix('.partial')
    with tmp.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as compressed,tarfile.open(fileobj=compressed,mode='w|') as tar:
        for name,p in sorted({**paths,'manifest.json':manifest}.items()):
            data=p.read_bytes()
            if name!='manifest.json' and digest(data)!=entries[name]:
                raise SystemExit(f'Export incomplete: {p.name} ({case_id})')
            info=tarfile.TarInfo(str(p.relative_to(source)))
            info.size=len(data)
            info.mode=0o600
            tar.addfile(info,io.BytesIO(data))
    with tarfile.open(tmp) as tar:
        for member in tar:
            name=Path(member.name).relative_to(folder.relative_to(source))
            if name.as_posix()=='manifest.json':
                assert tar.extractfile(member).read()==manifest.read_bytes()
            else:
                assert digest(tar.extractfile(member).read())==entries[name.as_posix()]
    tmp.rename(archive)
    print(case_id,archive.stat().st_size)
