"""Independent local CPU archival and refusal checks; no external services."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HELPER = Path(__file__).resolve().parents[1] / 'operations/archive_evidence.py'
spec = importlib.util.spec_from_file_location('archive_review_subject', HELPER)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)

class ArchiveReview(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base/'snapshot'; self.source.mkdir()
        (self.source/'raw.json').write_bytes(b'{"reasoning":"retained","tokens":[151667,1]}\n')
        (self.source/'nested').mkdir()
        (self.source/'nested'/'résultat.bin').write_bytes(bytes(range(256)))
        self.receipt = self.base/'receipt.json'
        self.data = dict(source_stable=True, byte_verified=True, destination=str(self.source), file_count=2,
                         source_instance='synthetic-fixture', label='fixture', source_inventory=a.inventory(self.source))
        self.write_receipt()
    def write_receipt(self):
        self.receipt.write_text(json.dumps(self.data))
    def archive(self, name='output'):
        with contextlib.redirect_stdout(io.StringIO()):
            a.archive(self.source, self.receipt, self.base/name)
        return self.base/name
    def test_roundtrip_and_deterministic_archive(self):
        first = self.archive('first'); second = self.archive('second')
        self.assertEqual((first/'raw-evidence.tar.gz').read_bytes(), (second/'raw-evidence.tar.gz').read_bytes())
        with tarfile.open(first/'raw-evidence.tar.gz') as tar:
            got = {m.name: hashlib.sha256(tar.extractfile(m).read()).hexdigest() for m in tar}
        self.assertEqual(got, self.data['source_inventory'])
        self.assertEqual((first/'source-export-receipt.json').read_bytes(), self.receipt.read_bytes())
        report = json.loads((first/'archive-verification.json').read_text())
        self.assertTrue(report['source_unchanged']); self.assertTrue(report['every_member_hash_verified'])
        self.assertEqual(report['helper_sha256'], hashlib.sha256(HELPER.read_bytes()).hexdigest())
    def test_changed_file_refused(self):
        (self.source/'raw.json').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'inventory mismatch'): self.archive()
    def test_extra_file_refused(self):
        (self.source/'extra').write_text('extra')
        with self.assertRaisesRegex(ValueError, 'inventory mismatch'): self.archive()
    def test_unverified_receipt_refused(self):
        self.data['byte_verified'] = False; self.write_receipt()
        with self.assertRaisesRegex(ValueError, 'Unverified'): self.archive()
    def test_other_destination_refused(self):
        self.data['destination'] = str(self.base/'other'); self.write_receipt()
        with self.assertRaisesRegex(ValueError, 'different snapshot'): self.archive()
    def test_symlink_and_fifo_refused(self):
        link = self.source/'link'; link.symlink_to(self.source/'raw.json')
        with self.assertRaisesRegex(ValueError, 'Symlink'): self.archive()
        link.unlink(); os.mkfifo(link)
        with self.assertRaisesRegex(ValueError, 'Nonregular'): self.archive()
    def test_existing_and_nested_output_refused(self):
        self.archive()
        with self.assertRaises(FileExistsError): self.archive()
        with self.assertRaisesRegex(ValueError, 'outside snapshot'): self.archive('snapshot/output')
    def test_receipt_mutation_during_archive_refused(self):
        original = a.inventory; calls = 0
        def changed(root):
            nonlocal calls
            calls += 1
            if calls == 2: self.receipt.write_bytes(self.receipt.read_bytes()+b'\n')
            return original(root)
        with patch.object(a, 'inventory', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'Source or receipt changed'): self.archive()
        self.assertFalse((self.base/'output/archive-verification.json').exists())
    def test_snapshot_mutation_during_archive_refused(self):
        original = a.inventory; calls = 0
        def changed(root):
            nonlocal calls
            calls += 1
            if calls == 2: (self.source/'raw.json').write_bytes(b'mutated late')
            return original(root)
        with patch.object(a, 'inventory', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'Source or receipt changed'): self.archive()
        self.assertFalse((self.base/'output/archive-verification.json').exists())

if __name__ == '__main__': unittest.main()
