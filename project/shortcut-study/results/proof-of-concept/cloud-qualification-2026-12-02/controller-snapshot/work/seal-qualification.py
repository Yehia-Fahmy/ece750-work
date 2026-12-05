from pathlib import Path
from hashlib import sha256
from subprocess import check_output
repo=Path(__file__).resolve().parent/'ece750-work'
study=Path('project/shortcut-study')
parent=study/'results/proof-of-concept/cloud-qualification-2026-12-02'
qual=parent/'qualification-v1'
base=parent.parent/'mac14b-readiness-mechanisms-v1-20261201'
files={base/'planned-config.json',base/'server/selected-template.jinja'}
files.update(parent/name for name in ('AMENDMENT.md','RUNBOOK.md','Dockerfile','cloud_operator.py'))
files.update(p.relative_to(repo) for p in (repo/study/'src').rglob('*.py'))
files.update(p.relative_to(repo) for p in (repo/qual).iterdir() if p.is_file() and p.name not in ('SHA256SUMS','REVIEW.md','REVIEW.json'))
assert all(not (repo/p).is_symlink() for p in files)
data=''.join(f'{sha256((repo/p).read_bytes()).hexdigest()}  {p}\n' for p in sorted(files))
(repo/qual/'SHA256SUMS').write_text(data)
print(len(files),sha256(data.encode()).hexdigest())
