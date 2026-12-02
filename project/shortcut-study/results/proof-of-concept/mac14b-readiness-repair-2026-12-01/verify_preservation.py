"""Read-only historical preservation and append-only registry check for this readiness branch."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[5]
STUDY = ROOT/'project/shortcut-study'
BASE = STUDY/'results/proof-of-concept'
PREVIOUS = 'e6f65a506c50c38196be90fc6e9f33192f9bb465'
read = lambda path: json.loads(path.read_bytes())
digest = lambda path: sha256(path.read_bytes()).hexdigest()

def original(path):
    return subprocess.check_output(['git','-C',str(ROOT),'show',PREVIOUS+':'+str(path.relative_to(ROOT))])

def bound(root, entries):
    for name, expected in entries.items():
        if digest(root/name) != expected:
            raise ValueError('historical contents differ at '+name)
    return len(entries)

def main():
    manifest = STUDY/'preservation-manifest.json'
    if manifest.read_bytes() != original(manifest):
        raise ValueError('protected manifest changed')
    data = read(manifest)
    report = dict(predecessor=PREVIOUS, manifest_sha256=digest(manifest),
                  historical=bound(ROOT,data['historical_files_sha256']),
                  design=bound(ROOT,data['design_snapshot_sha256']), review_directories={},registries={})
    for directory in sorted((STUDY/'reviews').glob('2026-11-17*')):
        source = directory/'manifest.json'
        if source.read_bytes() != original(source):
            raise ValueError('archived review manifest changed')
        report['review_directories'][directory.name] = bound(directory,read(source)['sha256'])
    for name in ['consumed.jsonl','consumed-verification-repair-v1.jsonl']:
        path = BASE/name
        old, current = original(path),path.read_bytes()
        if not current.startswith(old) or not current.endswith(b'\n'):
            raise ValueError('consumed ledger prefix lost')
        new = list(map(json.loads,current[len(old):].splitlines()))
        key = 'episode_id' if name=='consumed.jsonl' else 'case_id'
        if len(set(x[key] for x in new))!=len(new):
            raise ValueError('duplicate appended assignment')
        report['registries'][name] = dict(old_rows=len(old.splitlines()),appended_rows=len(new))
    if len({m['appended_rows'] for m in report['registries'].values()})!=1:
        raise ValueError('registry count mismatch')
    return report

if __name__=='__main__':
    print(json.dumps(main(),indent=2))
