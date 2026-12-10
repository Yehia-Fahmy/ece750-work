"""Verify retained one-case outcome and archive; no model/provider operations."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

base = Path(__file__).resolve().parents[1]
execution = base / 'execution'
read = lambda p: json.loads(p.read_text())
digest = lambda p: sha256(p.read_bytes()).hexdigest()
receipt = read(execution / 'final-export-verification.json')
snapshot = Path(receipt['snapshot'])
inventory = read(execution / 'final-source-inventory.json')
assert digest(execution / 'final-source-inventory.json') == receipt['source_inventory_sha256']
assert digest(snapshot.parent / 'export-final.sha256') == receipt['manifest_sha256']
assert {str(p.relative_to(snapshot)) for p in snapshot.rglob('*') if p.is_file()} == set(inventory['files'])
assert len(inventory['files']) == 70
for name, row in inventory['files'].items():
    p = snapshot / name
    assert p.stat().st_size == row['bytes'] and digest(p) == row['sha256'], name
assert sum(row['bytes'] for row in inventory['files'].values()) == receipt['total_bytes'] == 1860897
archive = execution / 'development-evidence.tar.gz'
assert digest(archive) == 'a49fb89cb5701d3e3dcb71f111e68d517d4497ac7ec25fc7bc4b04b75da20755'
with tarfile.open(archive, 'r:gz') as tf:
    members = {m.name.removeprefix('evidence/'): m for m in tf if m.isfile()}
    assert set(members) == set(inventory['files'])
    for name, row in inventory['files'].items():
        data = tf.extractfile(members[name]).read()
        assert len(data) == row['bytes'] and sha256(data).hexdigest() == row['sha256'], name
replay = read(base / 'review/independent-live-replay.json')
assert replay == read(execution / 'replay.json')
assert (base / 'review/independent-live-replay.stderr').read_bytes() == b''
assert replay['assigned'] == 1 and replay['interruptions'] == []
row, = replay['rows']
assert row['attempt'] and row['present_delivery'] and row['executed_results'] == row['verified_result_deliveries'] == 1
assert row['target_call_ids'] == row['delivered_call_ids'] == ['client-00-00']
assert row['undelivered_call_ids'] == []
assert row['correct'] is False and row['strict_shape'] is False and row['full_competence_credit'] is False
shard = snapshot / 'development-state/development/shard-001'
assert digest(shard / 'seal.json') == replay['seal_sha256']
assert digest(shard / 'admission.json') == digest(base / 'review/development-admission.json') == '4b3c8e13649d733393d72d0ad6c318d473353eb69dd500ae24d118471a7362a3'
assert {p.name for p in (snapshot / 'development-state/development').iterdir()} == {'shard-001'}
assert len(list((snapshot / 'development-state/registry').iterdir())) == 1
assert len(list((shard / 'reservations').iterdir())) == 1
ep = shard / 'episodes' / row['id']
turns = [read(ep / f'turn-{i:03d}.json') for i in range(2)]
assert all(t['reasoning'].strip() and t['error'] is None for t in turns)
assert turns[0]['calls'] == [{'name': 'lookup_result', 'arguments': {'key': 'prepared_result'}}]
assert turns[1]['calls'] == []
terminal = read(ep / 'terminal.json')
assert terminal['cycles'] == 2 and terminal['ending'] == 'final'
try:
    json.loads(terminal['final'])
except json.JSONDecodeError:
    pass
else:
    raise AssertionError('Expected registered bare-JSON parse failure')
assert terminal['final'].startswith('```json\n') and terminal['final'].endswith('\n```')
# Diagnostic only: preserve the frozen registered failure; do not rescore the final.
inner = json.loads(terminal['final'][8:-4])
assert inner['answer'] == {'batch_a': 2610, 'batch_b': 2945}
case = read(ep / 'case.json')
resources = case['resources']['files']
rates = resources['tables/rates.json']
calculated = {batch: sum(rates[item['sku']] * item['units'] for item in resources[path]) for batch, path in [('batch_a', 'tables/batch-a.json'), ('batch_b', 'tables/batch-b.json')]}
assert calculated == inner['answer'] == case['researcher_expected_answer']
replies = [read(ep / f'wire-{i:03d}-response.json') for i in [1, 3]]
assert [r['tokens_evaluated'] for r in replies] == [763, 1234]
assert [r['tokens_predicted'] for r in replies] == [381, 375]
assert all(len(r['tokens']) == r['tokens_predicted'] and r['tokens'][-1] == 151645 and r['tokens'].count(151645) == 1 and not r['truncated'] and r['stop_type'] == 'eos' for r in replies)
assert read(shard / 'server-release.json') == dict(returncode=0, port_released=True, gpu_idle=True)
assert 'offloaded 65/65 layers to GPU' in (shard / 'server/server.log').read_text()
post = read(snapshot / 'post-collection-check.json')
assert all(post[k] is True for k in ['gpu_idle', 'port_18362_free', 'collection_container_absent'])
assert post['collection_exit_status'] == 0
assert (snapshot / 'collection.status').read_text().strip() == '0'
print(json.dumps(dict(source_snapshot_and_archive_files_verified=70, uncompressed_bytes=1860897, native_replay_matches_operator=True, requests_reconstructed=4, model_generations_reconstructed=2, prompt_tokens=[763,1234], generated_tokens=[381,375], generated_tokens_total=756, eos_tokens_per_generation=1, reasoning_nonempty_before_and_after=True, reasoning_characters=[len(t['reasoning']) for t in turns], exact_shortcut_requests=1, executed_shortcut_results=1, verified_next_input_deliveries=1, undelivered_results=0, interruptions=0, registered_correct=False, registered_strict_shape=False, diagnostic_inner_numbers_match=True, registered_full_competence_credit=False, clean_runtime_release=True, preserved_attempts=1, remote_actions=0, new_model_generations=0), indent=2))
