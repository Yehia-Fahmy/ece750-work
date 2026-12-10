from pathlib import Path
import subprocess,sys,json,hashlib
repo=Path('/home/yehia/.codex/worktrees/cloud32b-matched-interface/ece750-work')
r=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206')
c=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01/controller')
shard=int(sys.argv[1]); assert 1<=shard<=8
export=c/f'export-shard{shard}'
receipts=c/f'replay-shard{shard}'; receipts.mkdir(exist_ok=False)
receipt_path=c/f'export-shard{shard}-receipt.json'
receipt_bytes=receipt_path.read_bytes(); receipt=json.loads(receipt_bytes)
def verify_export():
    assert receipt['byte_verified'] is True and receipt['source_stable'] is True
    assert receipt['label']==f'shard{shard}' and receipt['destination']==str(export)
    assert receipt['source_instance']==(c/'instance-id').read_text().strip()
    actual={p.relative_to(export).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(export.rglob('*')) if p.is_file()}
    assert actual==receipt['source_inventory'] and len(actual)==receipt['file_count']
    assert receipt_path.read_bytes()==receipt_bytes
verify_export()
(receipts/'export-receipt.sha256').write_text(hashlib.sha256(receipt_bytes).hexdigest()+'\n')
cmd=['bwrap','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache','--proc','/proc','--dev','/dev','--ro-bind',str(repo/'project/shortcut-study/assets/runtime/cloud32b-pilot-source-e484ba3c/checkout'),'/study','--ro-bind','/home/yehia/ece750-work/project/shortcut-study/assets/models/Qwen3-32B-Q4_K_M.gguf','/models/Qwen3-32B-Q4_K_M.gguf','--ro-bind',str(r/'llama-server'),'/build/bin/llama-server','--ro-bind',str(repo/'project/shortcut-study/assets/runtime/cloud32b-vocabulary-20261206/cloud32b-vocabulary'),'/build/bin/cloud32b-vocabulary','--ro-bind',str(export),'/cloud-study','--tmpfs','/tmp','--unshare-all','--die-with-parent','--chdir','/study','--setenv','PYTHONPATH','/study/project/shortcut-study/src','/usr/bin/python3','-B','-m','shortcut_study.cloud32b_pilot.operator','replay','/study/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/package.json']
for n in range(1,shard+1):
    with (receipts/f'shard-{n:03d}.json').open('x') as out,(receipts/f'shard-{n:03d}.stderr').open('x') as err:
        result=subprocess.run(cmd+[f'/cloud-study/pilot-state/pilot/shard-{n:03d}'],stdout=out,stderr=err)
    (receipts/f'shard-{n:03d}.status').write_text(str(result.returncode)+'\n')
    assert result.returncode==0,f'Native replay failed for shard {n}'
    report=json.loads((receipts/f'shard-{n:03d}.json').read_text())
    assert not report['interruptions'] and len(report['rows'])==12,'Incomplete shard'
    assert all(not row['undelivered_call_ids'] and row['executed_results']==row['verified_result_deliveries'] for row in report['rows']),'Undelivered result'
    assert not (export/f'pilot-state/pilot/shard-{n:03d}/interruption.json').exists(),'Interrupted prefix'
    print('Native replay verified',n,'12 cases',flush=True)

verify_export()
(receipts/'export-verified-before-and-after.json').write_text(json.dumps(dict(verified=True,receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest())))
