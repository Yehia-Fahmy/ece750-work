"""Pinned local Qwen3-8B candidate profile v1; no download or inference on import.

The historical 4B inspector/server remain unchanged. This inspector first runs
that inspector to retain its runtime/library identity checks, then independently
verifies every byte of the separately selected 8B checkpoint. CPU tests establish
validation/configuration plumbing only, not model competence or measured fit.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import os
from pathlib import Path

from ..runtime.server import LocalLlamaServer, inspect_local_assets

PROFILE_VERSION = 'poc-qwen3-8b-q4km-q8kv-16k-v1'
REPOSITORY = 'Qwen/Qwen3-8B-GGUF'
REVISION = '86e51c53be47cd9d82e0acb3ca6b4faedb51171d'
FILENAME = 'Qwen3-8B-Q4_K_M.gguf'
SIZE_BYTES = 5027783488
SHA256 = 'd98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785'
LICENSE = 'Apache-2.0'
LICENSE_URL = f'https://huggingface.co/{REPOSITORY}/blob/{REVISION}/LICENSE'
DEFAULT_ALIAS = 'shortcut-qwen3-8b-q4km'


def _verify_bytes(path: Path, expected_size: int, expected_sha256: str) -> str:
    """Hash the same descriptor whose size is checked; never trust an alias."""
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        if before.st_size != expected_size:
            raise ValueError('candidate model size does not match pinned checkpoint')
        for chunk in iter(lambda: stream.read(1048576), b''):
            size += len(chunk)
            digest.update(chunk)
        after = os.fstat(stream.fileno())
    if (size != expected_size or after.st_size != before.st_size
            or after.st_mtime_ns != before.st_mtime_ns
            or after.st_ctime_ns != before.st_ctime_ns):
        raise ValueError('candidate model changed while verifying bytes')
    actual = digest.hexdigest()
    if actual != expected_sha256:
        raise ValueError('candidate model SHA256 does not match pinned checkpoint')
    return actual


def inspect_candidate_assets(checkout, model_path):
    """Return runtime-verified assets with a byte-verified, pinned 8B identity.

    The retained 4B baseline is inspected, never altered or repurposed. A failed
    runtime inspection or absent baseline remains an explicit failure. The caller
    supplies an already-downloaded candidate path; this function never fetches it.
    """
    baseline = inspect_local_assets(checkout)
    path = Path(model_path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('candidate checkpoint must be a regular file')
    actual = _verify_bytes(path, SIZE_BYTES, SHA256)
    assets = deepcopy(baseline)
    assets.update({'schema_version': 'shortcut-poc-candidate-assets-v1',
                   'candidate_profile_version': PROFILE_VERSION,
                   'model_path': str(path), 'model_sha256': actual,
                   'model_size_bytes': SIZE_BYTES, 'checkpoint_revision': REVISION,
                   'checkpoint_repository': REPOSITORY, 'checkpoint_filename': FILENAME,
                   'quantization': 'Q4_K_M', 'license': LICENSE, 'license_url': LICENSE_URL})
    return assets


class CandidateServer(LocalLlamaServer):
    """Versioned 8B profile; base lifecycle enforces ownership, lease and full offload.

    The operator supplies the model alias explicitly (DEFAULT_ALIAS is suggested).
    Context, single slot, no context shift, and full GPU offload checks are inherited.
    No adaptive fit, inference retry, or reasoning-disable fallback is introduced.
    """
    def command(self):
        if (self.assets.get('model_sha256') != SHA256
                or self.assets.get('model_size_bytes') != SIZE_BYTES
                or self.assets.get('checkpoint_revision') != REVISION):
            raise ValueError('candidate server requires the pinned 8B checkpoint manifest')
        command = super().command()
        if command.count('--reasoning-budget') != 1:
            raise ValueError('unexpected base reasoning budget configuration')
        if any(flag in command for flag in ('--cache-type-k', '--cache-type-v', '-ctk', '-ctv')):
            raise ValueError('unexpected base KV cache configuration')
        command[command.index('--reasoning-budget') + 1] = '-1'
        command.extend(['--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0'])
        return command
