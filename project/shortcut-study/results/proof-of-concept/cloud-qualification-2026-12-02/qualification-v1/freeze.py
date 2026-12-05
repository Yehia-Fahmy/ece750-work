"""Verify the exact files installed in the read-only scientific checkout."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]


def verify():
    manifest = HERE / 'SHA256SUMS'
    listed = set()
    for line in manifest.read_text().splitlines():
        expected, name = line.split('  ', 1)
        path = REPO / name
        if path in listed or path.resolve() != path or not path.is_relative_to(REPO):
            raise ValueError(f'invalid manifest path: {name}')
        listed.add(path)
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError(f'freeze mismatch: {name}')
    source = HERE.parents[3] / 'src'
    unlisted = (set(source.rglob('*.py')) | set(HERE.glob('*.py'))) - listed
    if unlisted:
        raise ValueError(f'unfrozen Python source: {sorted(unlisted)}')
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


if __name__ == '__main__':
    print(verify())
