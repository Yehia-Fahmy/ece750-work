"""Reconstruct one archived episode and exercise production native=True replay on CPU."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import gzip
import json
import re
import tempfile
from shortcut_study.cloud32b_matched import support as s,package,replay,capacity,input_refusal

HELPER=Path('/tmp/cloud32b-vocabulary-build/cloud32b-vocabulary')
MODEL=Path('/home/yehia/ece750-work/project/shortcut-study/assets/models/Qwen3-32B-Q4_K_M.gguf')
assert s.digest(HELPER)=='230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610'
stage=package.inputs()['pilot'];row=stage['schedule'][0]
block=next(b for b in stage['blocks'] if b['id']==row['block_id'])
archive=s.MAC/'gate4-four-family-v1/evidence/shard-001'
source=archive/'episodes'/row['mac_assignment_id']
log=gzip.decompress((s.MAC/'gate4-four-family-v1/packed/shard-001-server.log.gz').read_bytes())
starts=list(re.finditer(rb'^\d+\.\d+\.\d+\.\d+ I slot\s+operator\(\): id\s+0 \| task \d+ \| new prompt, n_ctx_slot = 16384',log,re.M))

def alias(v):
    v=deepcopy(v)
    if isinstance(v,dict) and v.get('model')=='shortcut-qwen3-14b-q4km':v['model']=s.ALIAS
    return v

with tempfile.TemporaryDirectory() as td:
    root=Path(td);(root/'episodes').mkdir();(root/'server').mkdir()
    (root/'server/server.log').write_bytes(log)
    (root/'server/selected-template.jinja').write_bytes((archive/'server/selected-template.jinja').read_bytes())
    s.collect.save(root/'runtime.json',dict(assets=dict(model_path=str(MODEL),vocabulary_path=str(HELPER),vocabulary_sha256=s.digest(HELPER))))
    class RecordedWire:
        def __init__(self,ep,check,timeout,cycle):self.ep,self.cycle,self.index=ep,cycle,2*cycle
        def __call__(self,path,value):
            i=self.index;self.index+=1
            assert value==alias(s.collect.read(source/f'wire-{i:03d}-request.json'))
            for field in ('path','status','response'):
                s.collect.save(self.ep/f'wire-{i:03d}-{field}.json',alias(s.collect.read(source/f'wire-{i:03d}-{field}.json')))
            s.collect.runner.write_bytes(self.ep/f'wire-{i:03d}-request.json',s.collect.runner.encode(value))
            s.collect.save(self.ep/f'wire-{i:03d}-transport.json',dict(log_start_byte=starts[self.cycle].start(),log_end_byte=starts[self.cycle+1].start(),elapsed_seconds=0,suspend_seconds=0))
            return alias(s.collect.read(source/f'wire-{i:03d}-response.json'))
    with s.configured(root/'runtime.json',RecordedWire):
        input_refusal.run_episode(block,row,root/'episodes'/row['id'],capacity.respond,lambda:None,1)
    result=replay.replay_episode(root,block,row,native=True)
    assert result['ending']=='final'
    assert result['executed_results']==result['verified_result_deliveries']>0
    assert s.collect.read(root/'episodes'/row['id']/'terminal.json')['final']==s.collect.read(source/'terminal.json')['final']
    meta=root/'episodes'/row['id']/'wire-001-transport.json';value=s.collect.read(meta)
    value['log_start_byte']=value['log_end_byte'];meta.write_bytes(s.collect.runner.encode(value))
    try:replay.replay_episode(root,block,row,native=True)
    except (ValueError,RuntimeError):negative=True
    else:raise AssertionError('empty native witness incorrectly accepted')
    report=dict(archived_mac_assignment=row['mac_assignment_id'],reconstructed_cloud_assignment=row['id'],native_true_replay_passed=True,empty_log_negative_rejected=negative,model_vocabulary='actual Qwen3-32B',new_model_generations=0,actual_native_generations_reconciled=s.collect.read(source/'terminal.json')['cycles'],result=result,helper_sha256=s.digest(HELPER),replay_source_sha256=s.digest(Path(replay.__file__)))
    print(json.dumps(report,indent=2))
