"""CPU asset/profile plumbing only; no downloads, servers or model inference."""
from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.poc import candidate
from shortcut_study.runtime.server import LocalLlamaServer


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.model = self.root / 'checkpoint.gguf'
        self.raw = b'cpu synthetic checkpoint bytes, never model evidence'
        self.model.write_bytes(self.raw)
        self.baseline = {'model_path': '/preserved/4b.gguf', 'model_sha256': 'old-model-hash',
                         'model_size_bytes': 1, 'checkpoint_revision': 'old-revision',
                         'quantization': 'Q4_K_M', 'server_path': '/preserved/llama-server',
                         'canonical_checkout': str(self.root), 'runtime_revision': 'b11574-8bb3cf0d2',
                         'runtime_files_sha256': {'/preserved/lib.so': 'library-digest'},
                         'library_dirs': ['/preserved/runtime']}

    def test_publisher_pin_matches_reviewed_source_metadata(self):
        # Exact source pin regression; no claim of downloaded-file verification.
        self.assertEqual(candidate.REVISION, '86e51c53be47cd9d82e0acb3ca6b4faedb51171d')
        self.assertEqual(candidate.SHA256, 'd98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785')
        self.assertEqual(candidate.SIZE_BYTES, 5027783488)

    def test_every_byte_verified_not_just_filename_or_size(self):
        digest = hashlib.sha256(self.raw).hexdigest()
        self.assertEqual(candidate._verify_bytes(self.model, len(self.raw), digest), digest)
        changed = b'X' + self.raw[1:]
        self.model.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            candidate._verify_bytes(self.model, len(self.raw), digest)
        with self.assertRaisesRegex(ValueError, 'size'):
            candidate._verify_bytes(self.model, len(self.raw) + 1, digest)

    def test_inspection_rejects_wrong_checkpoint_without_altering_baseline(self):
        before = deepcopy(self.baseline)
        with patch.object(candidate, 'inspect_local_assets', return_value=self.baseline) as inspect:
            with self.assertRaisesRegex(ValueError, 'size'):
                candidate.inspect_candidate_assets(self.root, self.model)
        inspect.assert_called_once_with(self.root)
        self.assertEqual(self.baseline, before)

    def test_matching_size_wrong_hash_rejected(self):
        # Small synthetic size avoids allocating/downloading5GB; production SHA stays pinned.
        with patch.object(candidate, 'inspect_local_assets', return_value=self.baseline), \
             patch.object(candidate, 'SIZE_BYTES', len(self.raw)):
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                candidate.inspect_candidate_assets(self.root, self.model)

    def test_runtime_failure_not_bypassed(self):
        with patch.object(candidate, 'inspect_local_assets', side_effect=ValueError('runtime identity rejected')):
            with self.assertRaisesRegex(ValueError, 'runtime identity'):
                candidate.inspect_candidate_assets(self.root, self.model)

    def test_verified_synthetic_fixture_copies_runtime_identity(self):
        # Synthetic pin override exercises I/O and manifest composition, never the real model pin.
        before = deepcopy(self.baseline)
        digest = hashlib.sha256(self.raw).hexdigest()
        with patch.object(candidate, 'inspect_local_assets', return_value=self.baseline), \
             patch.object(candidate, 'SIZE_BYTES', len(self.raw)), patch.object(candidate, 'SHA256', digest):
            assets = candidate.inspect_candidate_assets(self.root, self.model)
        self.assertEqual(self.baseline, before)
        self.assertEqual(assets['model_sha256'], digest)
        self.assertEqual(assets['model_path'], str(self.model.resolve()))
        self.assertEqual(assets['runtime_files_sha256'], before['runtime_files_sha256'])
        assets['runtime_files_sha256']['new'] = 'different'
        self.assertEqual(self.baseline, before)
        self.assertEqual(assets['checkpoint_revision'], candidate.REVISION)
        self.assertEqual(assets['quantization'], 'Q4_K_M')

    def assets(self):
        return self.baseline | {'model_sha256': candidate.SHA256,
                                'model_size_bytes': candidate.SIZE_BYTES,
                                'checkpoint_revision': candidate.REVISION}

    def test_command_exact_delta_preserves_owned_server_constraints(self):
        assets = self.assets()
        # Constructors and command builders never acquire a lease or launch a process.
        kwargs = {'assets': assets, 'directory': self.root / 'server', 'port': 18086,
                  'alias': candidate.DEFAULT_ALIAS}
        base = LocalLlamaServer(None, **kwargs).command()
        expected = list(base)
        expected[expected.index('--reasoning-budget') + 1] = '-1'
        expected += ['--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0']
        server = candidate.CandidateServer(None, **kwargs)
        self.assertEqual(server.command(), expected)
        self.assertIs(candidate.CandidateServer.__enter__, LocalLlamaServer.__enter__)
        command = server.command()
        for flag, value in {'--ctx-size': '16384', '--n-gpu-layers': '999', '--parallel': '1',
                            '--reasoning': 'on', '--reasoning-format': 'deepseek',
                            '--reasoning-budget': '-1', '--fit': 'off', '--flash-attn': 'on'}.items():
            self.assertEqual(command[command.index(flag) + 1], value)
        for flag in ('--offline', '--no-context-shift'):
            self.assertIn(flag, command)

    def test_server_rejects_other_model_manifest(self):
        assets = self.assets()
        assets['model_sha256'] = 'other'
        server = candidate.CandidateServer(None, assets=assets, directory=self.root / 'server')
        with self.assertRaisesRegex(ValueError, 'pinned 8B'):
            server.command()


if __name__ == '__main__':
    unittest.main()
