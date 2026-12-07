"""Archive one authenticated raw snapshot without changing its files.

The archive contains only regular files from the exact receipt inventory.
Verification reads every archived member; extraction is not required.
"""
import argparse
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Symlink in evidence snapshot')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha(path.read_bytes())
        elif not path.is_dir():
            raise ValueError('Nonregular evidence entry')
    return result


def archive(snapshot, receipt_path, output):
    snapshot = snapshot.resolve(strict=True)
    receipt_bytes = receipt_path.read_bytes()
    receipt = json.loads(receipt_bytes)
    expected = receipt['source_inventory']
    if not (receipt['source_stable'] is True and receipt['byte_verified'] is True):
        raise ValueError('Unverified source receipt')
    if Path(receipt['destination']).resolve() != snapshot:
        raise ValueError('Receipt belongs to a different snapshot')
    if receipt['file_count'] != len(expected) or inventory(snapshot) != expected:
        raise ValueError('Snapshot inventory mismatch')
    for name in expected:
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or path.as_posix() != name:
            raise ValueError('Unsafe archive member')
    output = output.resolve()
    if output == snapshot or snapshot in output.parents:
        raise ValueError('Archive output must be outside snapshot')
    output.mkdir(parents=True, exist_ok=False)
    target = output / 'raw-evidence.tar.gz'
    total_bytes = 0
    with target.open('xb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name, digest in sorted(expected.items()):
                    data = (snapshot / name).read_bytes()
                    if sha(data) != digest:
                        raise ValueError('Source changed during archive')
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    member.mode = 0o644
                    tar.addfile(member, io.BytesIO(data))
                    total_bytes += len(data)
    observed = {}
    with tarfile.open(target, 'r:gz') as tar:
        for member in tar:
            if not member.isfile() or member.name in observed:
                raise ValueError('Unexpected or duplicate archive member')
            stream = tar.extractfile(member)
            observed[member.name] = sha(stream.read())
    if observed != expected:
        raise ValueError('Archive member verification failed')
    if inventory(snapshot) != expected or receipt_path.read_bytes() != receipt_bytes:
        raise ValueError('Source or receipt changed during archive')
    (output / 'source-export-receipt.json').write_bytes(receipt_bytes)
    report = dict(
        schema='cloud32b-raw-evidence-archive-v1',
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        source_instance=receipt['source_instance'], source_label=receipt['label'],
        receipt_sha256=sha(receipt_bytes), file_count=len(expected),
        uncompressed_bytes=total_bytes, archive_bytes=target.stat().st_size,
        archive_sha256=sha(target.read_bytes()),
        every_member_hash_verified=True, source_unchanged=True,
        helper_sha256=sha(Path(__file__).read_bytes()),
    )
    (output / 'archive-verification.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    archive(args.snapshot, args.receipt, args.out)
