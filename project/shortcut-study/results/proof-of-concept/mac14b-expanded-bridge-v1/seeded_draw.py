"""In-memory API for a subsequent, separately preregistered allocation."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from sampler import BRIDGE, DRY, HERE, _assemble, v2


def _ledger(path, expected_sha256):
    content = Path(path).read_bytes()
    if sha256(content).hexdigest() != expected_sha256:
        raise ValueError('ledger differs from required pre-allocation binding')
    def fields(items):
        if len(dict(items)) != len(items):
            raise ValueError('duplicate ledger field')
        return dict(items)
    record = json.loads(content,object_pairs_hook=fields)
    if record['schema'] != 'mac-four-family-allocation-ledger-v1':
        raise ValueError('unknown ledger schema')
    if record['bridge_blocks_sha256'] != v2.stamp(HERE/'blocks.json'):
        raise ValueError('ledger has a different bridge cutoff')
    stamp = datetime.fromisoformat(record['through_utc'].replace('Z','+00:00'))
    if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
        raise ValueError('a UTC registry snapshot time is required')
    bindings = record['registry_snapshot_sha256']
    if not isinstance(bindings,dict) or not bindings or not all(
        isinstance(k,str) and k.strip() and re.fullmatch('[0-9a-f]{64}',v) for k,v in bindings.items()
    ):
        raise ValueError('bind the authoritative reservation and exposure registry snapshots')
    digests = ('source_and_content_sha256','canonical_graph_sha256','legacy_only_debug_96_sha256','debug_112_sha256')
    for key in (*digests,'shortcut_receipts','workspace_and_assignment_ids'):
        items = record[key]
        if (not isinstance(items,list) or not all(isinstance(v,str) and v.strip() for v in items)
                or len(set(items))!=len(items) or key in digests and not all(re.fullmatch('[0-9a-f]{64}',v) for v in items)):
            raise ValueError(f'invalid collision inventory {key}')
    return record


def draw_seeded(*, namespace, seed, ledger_path, expected_ledger_sha256):
    """Draw 544 workspaces in memory, with required cutoff and collision inventory.

    The caller must preregister namespace/seed, reconcile and lock the authoritative
    registries, independently bind the ledger, and atomically claim the result.
    This function neither reserves workspaces nor invokes an actor.
    """
    if (not isinstance(namespace,str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',namespace)
            or namespace in (BRIDGE,DRY) or not isinstance(seed,str) or not seed.strip()):
        raise ValueError('provide a distinct registered namespace and a nonempty explicit seed string')
    ledger = _ledger(ledger_path,expected_ledger_sha256)
    key = v2.hash_text(json.dumps([namespace,seed,expected_ledger_sha256],separators=(',',':')))
    domain = 'expanded-seeded-'+namespace+'-'+key
    blocks, rows, receipt = _assemble(domain,v2.read(HERE/'blocks.json'),ledger)
    receipt['draw_binding'] = dict(preregistered_namespace=namespace,seed_sha256=v2.hash_text(seed),
                                   combined_draw_key_sha256=key,input_ledger_sha256=expected_ledger_sha256,
                                   through_utc=ledger['through_utc'],registry_snapshot_sha256=ledger['registry_snapshot_sha256'],
                                   bridge_blocks_sha256=ledger['bridge_blocks_sha256'])
    return blocks,rows,receipt
