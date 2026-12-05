"""Verify a complete captured export assembled from published per-case and shared archives."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('inventory',type=Path)
args=parser.parse_args()
base=Path(__file__).resolve().parent
export=base/'cloud32b-evidence/export'
result=next((base.parent/'ece750-work/project').rglob('qualification-run-2026-12-04/RESULT.md')).parent
def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
inventory={}
for line in args.inventory.read_text().splitlines():
    h,name=line.split('  ',1)
    path=Path(name)
    assert name.startswith('./') and '..' not in path.parts and path not in inventory
    inventory[path]=h
actual={p.relative_to(export):sha(p) for p in export.rglob('*') if p.is_file()}
assert actual==inventory, (set(actual)^set(inventory),[str(p) for p in actual.keys()&inventory.keys() if actual[p]!=inventory[p]])
shared=result/'export-metadata.tar.gz'
with shared.open('wb') as stream,gzip.GzipFile(filename='',mode='wb',mtime=0,fileobj=stream) as gz,tarfile.open(mode='w|',fileobj=gz) as archive:
    for name in sorted(inventory):
        if name.parts[:2]==('qualification-v1','runs'): continue
        info=tarfile.TarInfo(str(name))
        data=(export/name).read_bytes()
        info.mode=0o600
        info.size=len(data)
        archive.addfile(info,io.BytesIO(data))
archives=sorted((result/'case-archives').glob('*.tar.gz'))+[shared]
with tempfile.TemporaryDirectory(dir=base) as copy:
    dest=Path(copy)
    for file in archives:
        with tarfile.open(file) as archive:
            archive.extractall(dest,filter='data')
    restored={p.relative_to(dest):sha(p) for p in dest.rglob('*') if p.is_file()}
    assert restored==inventory,'reconstruction mismatch'
(result/'export.sha256').write_bytes(args.inventory.read_bytes())
(result/'archives.sha256').write_text(''.join(f'{sha(f)}  {f.relative_to(result)}\n' for f in archives))
print(f'{len(archives)} archives reproduced {len(inventory)} provider-side file hashes.')
