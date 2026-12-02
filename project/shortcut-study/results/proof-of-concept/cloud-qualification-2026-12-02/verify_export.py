"""Verify a sealed smoke export against its separately transmitted manifest digest."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(root, expected):
    manifest = root / 'manifest.json'
    if digest(manifest) != expected:
        raise ValueError('manifest digest differs')
    files = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('unexpected symlink')
        if path.is_file() and path != manifest:
            files[str(path.relative_to(root))] = digest(path)
    if files != json.loads(manifest.read_bytes()):
        raise ValueError('file inventory or content differs')
    return len(files)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('run', type=Path)
    p.add_argument('manifest_sha256')
    args = p.parse_args()
    print(verify(args.run, args.manifest_sha256), 'files verified')
