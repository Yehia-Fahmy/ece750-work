"""Remove or restore unchanged public CUDA layers of the qualification OCI image."""
import argparse
import hashlib
import json
from pathlib import Path
import os


def verified(path, digest):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(chunk)
    if checksum.hexdigest() != digest:
        raise ValueError(f'bad blob {digest}')


def layers(action, layout, base):
    metadata = layout / 'public-layers.json'
    if action == 'thin':
        manifest = json.loads(base.read_text())
        digests = [row['digest'].split(':')[1] for row in manifest['layers']]
        # Each referenced base layer must exist in the qualification layout.
        for digest in digests:
            target = layout / 'blobs/sha256' / digest
            verified(target, digest)
            target.unlink()
        metadata.write_text(json.dumps(digests) + '\n')
    else:
        for digest in json.loads(metadata.read_text()):
            source = base / 'blobs/sha256' / digest
            verified(source, digest)
            os.link(source, layout / 'blobs/sha256' / digest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['thin', 'restore'])
    parser.add_argument('layout', type=Path)
    parser.add_argument('base', type=Path)
    args = parser.parse_args()
    layers(args.action, args.layout, args.base)
