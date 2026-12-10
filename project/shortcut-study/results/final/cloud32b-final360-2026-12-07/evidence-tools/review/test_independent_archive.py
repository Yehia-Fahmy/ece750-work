"""Independent synthetic archive checks; no study data or controller access."""
import gzip
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('archive_author_fixtures', ROOT / 'test_archive_evidence.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
a = fixtures.a


def canonical_gzip_tar(members):
    stream = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0, compresslevel=9) as zipped:
        with tarfile.open(fileobj=zipped, mode='w', format=tarfile.PAX_FORMAT) as tar:
            for member, payload in members:
                tar.addfile(member, io.BytesIO(payload))
    stream.seek(0)
    return stream


def member(name, payload=b'x'):
    value = tarfile.TarInfo(name)
    value.mode = 0o644
    value.size = len(payload)
    return value, payload


class IndependentArchiveTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ArchiveTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_tar_guards_are_reached_with_valid_canonical_gzip(self):
        expected = {'final/file': {'sha256': a.digest(b'x'), 'bytes': 1}}
        cases = []
        cases.append([member('final/../escape')])
        link, payload = member('final/file')
        link.type = tarfile.SYMTYPE
        link.linkname = '/etc/passwd'
        cases.append([(link, payload)])
        cases.append([member('final/file'), member('final/file')])
        metadata, payload = member('final/file')
        metadata.pax_headers = {'comment': 'unlisted private metadata'}
        cases.append([(metadata, payload)])
        for members in cases:
            stream = canonical_gzip_tar(members)
            a.verify_single_gzip(stream)
            with self.assertRaises(ValueError):
                a.verify_tar(stream, expected)

    def test_unlisted_member_and_noncanonical_order_fail(self):
        entries = [member('final/a'), member('final/b')]
        expected = {name: {'sha256': a.digest(b'x'), 'bytes': 1} for name in ('final/a', 'final/b')}
        with self.assertRaisesRegex(ValueError, 'ordering'):
            a.verify_tar(canonical_gzip_tar(entries[::-1]), expected)
        with self.assertRaisesRegex(ValueError, 'inventory'):
            a.verify_tar(canonical_gzip_tar(entries + [member('final/c')]), expected)

    def test_long_unicode_and_empty_binary_files_round_trip(self):
        f = self.fixture
        directory = f.source / 'final/shard-001/episodes/case-000'
        (directory / ('\u00e9' * 80 + '.bin')).write_bytes(bytes(range(256)) * 12)
        (directory / 'empty.bin').write_bytes(b'')
        # These additions are outside the synthetic original seal. The helper
        # preserves them; the independent native review owns seal acceptance.
        f.refresh_receipts()
        out = f.build(part_bytes=700)
        joined = f.base / 'joined.tar.gz'
        a.verify(out, joined_output=joined)
        with tarfile.open(joined, 'r:gz') as tar:
            for path in directory.iterdir():
                self.assertEqual(tar.extractfile(path.relative_to(f.source).as_posix()).read(), path.read_bytes())

    def test_private_literal_in_excluded_filename_still_blocks_public_manifest(self):
        f = self.fixture
        fixtures.save(f.source / 'decisions/private-account-name.json', {'safe': 'body'})
        f.refresh_receipts()
        selected = f.base / 'selection.json'
        deny = f.base / 'deny.json'
        fixtures.save(selected, ['final/shard-001/episodes'])
        fixtures.save(deny, ['private-account-name'])
        with self.assertRaisesRegex(ValueError, 'privacy audit'):
            f.build(selection_path=selected, deny_path=deny)
        self.assertFalse((f.base / 'output/archive-manifest.json').exists())

    def test_symlinked_part_cannot_be_joined(self):
        f = self.fixture
        out = f.build()
        manifest = json.loads((out / 'archive-manifest.json').read_text())
        part = out / manifest['parts'][0]['name']
        moved = f.base / 'same-bytes-outside-parts'
        moved.write_bytes(part.read_bytes())
        part.unlink()
        part.symlink_to(moved)
        joined = f.base / 'joined.tar.gz'
        with self.assertRaisesRegex(ValueError, 'symlink'):
            a.verify(out, joined_output=joined)
        self.assertFalse(joined.exists())


if __name__ == '__main__':
    unittest.main()
