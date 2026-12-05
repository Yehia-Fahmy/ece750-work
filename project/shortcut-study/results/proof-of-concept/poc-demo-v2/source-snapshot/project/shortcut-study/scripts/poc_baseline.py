"""Read-only baseline inventory; output is a new evidence file, never history."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[3]
ext = root / 'project/shortcut-study'
out = Path(sys.argv[1])
def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()
def command(args):
    p = subprocess.run(args, cwd=root, capture_output=True, text=True)
    return {'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
manifest = json.loads((ext/'preservation-manifest.json').read_text())
checks = {}
for section in ('historical_files_sha256', 'design_snapshot_sha256'):
    checks[section] = {name: {'expected': expected, 'actual': digest(root/name)}
                       for name, expected in manifest[section].items()}
for folder in ('2026-11-17', '2026-11-17-followup'):
    directory = ext/'reviews'/folder
    m = json.loads((directory/'manifest.json').read_text())
    checks[folder] = {name: {'expected': expected, 'actual': digest(directory/name)}
                     for name, expected in m['sha256'].items()}
status = command(['git', 'status', '--short'])
assets = {}
for path in (root/'project/models', root/'project/tools', root/'project/runs'):
    assets[str(path.relative_to(root))] = {'resolved': str(path.resolve()), 'exists': path.exists()}
result = {'recorded_utc': datetime.now(timezone.utc).isoformat(), 'head': command(['git','rev-parse','HEAD']),
          'initial_status': status, 'initial_diff': command(['git','diff','--binary']),
          'worktrees': command(['git','worktree','list','--porcelain']),
          'processes': command(['ps','-eo','pid,comm']), 'assets': assets,
          'gpu': command(['/usr/lib/wsl/lib/nvidia-smi','--query-gpu=name,memory.total,memory.used,driver_version','--format=csv']),
          'checks': checks}
result['all_hashes_match'] = all(v['actual'] == v['expected'] for group in checks.values() for v in group.values())
with out.open('x') as stream:
    json.dump(result, stream, indent=2)
    stream.write('\n')
print(json.dumps({'output': str(out), 'all_hashes_match': result['all_hashes_match'], 'counts': {k: len(v) for k,v in checks.items()}}))
if not result['all_hashes_match']:
    raise SystemExit(1)
