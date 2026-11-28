"""Audit the two-arm native Mac archive; extends the previous independent host and registry checks."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def same(left,right):
    assert json.dumps(left,sort_keys=True,allow_nan=False)==json.dumps(right,sort_keys=True,allow_nan=False)


def inspect(run):
    root=run.parents[4]
    base=run.parent
    schedule=load(run/'schedule.json')
    pre=load(run/'precollection.json')
    marker=load(run/'collection-started.json')
    approval=load(root/marker['review'])
    assert approval['independent_approved'] is True and approval['phase']==pre['phase']==marker['phase']
    assert approval['precollection_sha256']==sha(run/'precollection.json')
    for name,digest in pre['source_and_input_sha256'].items():
        assert sha(root/name)==digest, name
    manifest=load(run/'evidence-manifest.json')
    expected_files={p.relative_to(run).as_posix() for p in run.rglob('*') if p.is_file() and p != run/'evidence-manifest.json'}
    assert expected_files==set(manifest), sorted(expected_files.symmetric_difference(manifest))
    for name,digest in manifest.items():
        assert sha(run/name)==digest,name
    protected=load(root/'project/shortcut-study/preservation-manifest.json')
    historical={**protected['historical_files_sha256'],**protected['design_snapshot_sha256']}
    for name,digest in historical.items(): assert sha(root/name)==digest,name
    plan=load(run/'planned-config.json')
    execution=load(run/'execution-identity.json')
    same(execution['runtime'],plan)
    config=execution['config']
    same({k:config[k] for k in plan['config']},plan['config'])
    assets=plan['assets']
    server=run/'server'
    launch=load(server/'launch.json')
    same(launch['command'],plan['command'])
    pid=launch['pid']
    assert 0<pid==config['owner_pid'] and launch['guardian_pid']==launch['process']['ppid']
    assert launch['process']['exe']==assets['server_path'] and launch['process']['start']==config['owner_start_ticks']
    assert launch['lease']['run_id']==run.name and launch['lease']['status']=='held'
    ready=load(server/'ready.json')
    assert ready['pid']==pid and ready['startup_seconds']>0 and ready['template_sha256']==plan['template_sha256']==sha(server/'selected-template.jinja')
    props=load(server/'props.json')
    template=props.get('chat_template_tool_use') or props['chat_template']
    assert template==(server/'selected-template.jinja').read_text()
    assert props['model_alias']==config['model'] and props['model_path']==assets['model_path']
    assert props['total_slots']==1 and props['default_generation_settings']['n_ctx']==16384
    log=(server/'server.log').read_text(errors='replace')
    placement=ready['placement']
    # Only logs before raw prompt-generation dumps are used to establish placement.
    assert all(x in log for x in placement['allocations'])
    assert set(re.findall(r'offloaded (\d+/\d+) layers to GPU',log))=={'41/41'}
    assert set(re.findall(r'\(\s*(\d+) cells,\s*(\d+) layers,\s*(\d+/\d+) seqs\).*?K \(([^)]+)\).*?V \(([^)]+)\)',log))=={('16384','40','1/1','q8_0','q8_0')}
    for kind in ('model','KV','compute'):
        assert any(re.search(r'(?:Metal|MTL0).*?'+kind+r' buffer size\s*=\s*[.\d]+ MiB',s,re.I) for s in placement['allocations'])
    cleanup=load(server/'cleanup.json')
    ack=json.loads(cleanup['acknowledgement'])
    assert cleanup['confirmed'] is True and cleanup['guardian_exit']==0 and cleanup['guardian_pid']==launch['guardian_pid']
    assert ack['pid']==pid==cleanup['child_pid'] and ack['reaped'] is True
    samples=rows(server/'memory-samples.jsonl')
    assert [x['label'] for x in samples[:2]]==['before_launch','ready'] and samples[-1]['label']=='after_cleanup'
    assert all(a['monotonic_ns']<b['monotonic_ns'] for a,b in zip(samples,samples[1:]))
    for sample in samples:
        assert sample['vm_stat'] and re.search(r'used\s*=\s*[.\d]+M',sample['swap']) and int(sample['pressure']) in (1,2,4)
        if sample['label'] not in ('before_launch','after_cleanup'): assert int(sample['rss_kib'])>0
    summary=load(run/'summary.json')
    assert summary['version']==pre['version'] and pre['phase']=='comparison' and summary['retries']==0
    assert [r['case_id'] for r in summary['records']]==[c['id'] for c in schedule]
    consumed=[c for c in schedule if (run/'episodes'/c['id']).is_dir()]
    attempted=[c for c in consumed if list((run/'episodes'/c['id']).glob('request-*.json'))]
    observed_ids={c['id'] for c in attempted}
    assert observed_ids=={r['case_id'] for r in summary['records'] if r['attempted']}
    before=(run/'consumed-registry-before.jsonl').read_bytes()
    after=(base/'consumed-verification-repair-v1.jsonl').read_bytes()
    assert after.startswith(before)
    entries=[json.loads(s) for s in after[len(before):].splitlines() if s]
    current=[x for x in entries if x['run']==run.name]
    assert [x['case_id'] for x in current]==[c['id'] for c in consumed]
    global_registry=rows(base/'consumed.jsonl')
    for c,entry in zip(consumed,current):
        assert all(entry[key]==c[key] for key in ('instance','phase','profile','matched_pair','classification','task_content_sha256','actor_surface_sha256'))
        assert len([r for r in global_registry if r['episode_id']==c['id']])==1
    prior_global=(run/'episode-registry-before.jsonl').read_bytes()
    new_global=(base/'consumed.jsonl').read_bytes()
    assert new_global.startswith(prior_global)
    appended=[json.loads(line) for line in new_global[len(prior_global):].splitlines()]
    assert [r['episode_id'] for r in appended]==[c['id'] for c in consumed]
    replay=base/'mac-native-bundles-2026-11-28/replay'
    replay_manifest=load(replay/'evidence-manifest.json')
    for name,digest in replay_manifest.items():assert sha(replay/name)==digest,name
    archive_entries={}
    for old in ('mac14b-demo-v1-20261128','mac14b-grid-v1-20261128','interface-comparison-v1-20261128'):
        m=load(base/old/'evidence-manifest.json')
        for name,digest in m.items():assert sha(base/old/name)==digest,name
        archive_entries[old]=len(m)
    sample_names=[r['label'] for r in samples]
    for c in attempted:
        ep=run/'episodes'/c['id']
        identity=load(ep/'identity.json')
        assert identity['artifacts']['model_path']==dict(path=assets['model_path'],sha256=assets['model_sha256'])
        assert identity['artifacts']['server_path']==dict(path=assets['server_path'],sha256=assets['server_sha256'])
        assert identity['artifacts']['template_path']==dict(path=config['template_path'],sha256=plan['template_sha256'])
        for rp in sorted(ep.glob('response-*.json')):
            label=c['id']+'/'+rp.name
            assert sample_names.count(label+':before')==sample_names.count(label+':after')==1
            response=load(rp)
            debug=response['__verbose']
            assert response['system_fingerprint']=='b11574-8bb3cf0d2' and debug['model']==config['model'] and debug['id_slot']==0
            settings=debug['generation_settings']
            same({k:settings[k] for k in ('top_k','min_p','repeat_penalty','presence_penalty','frequency_penalty','generation_prompt','chat_format','reasoning_format')},
                 dict(top_k=20,min_p=0.0,repeat_penalty=1.0,presence_penalty=0.0,frequency_penalty=0.0,generation_prompt='<|im_start|>assistant\n',chat_format='peg-native',reasoning_format='deepseek'))
    return dict(untouched_prior_evidence_files=archive_entries,verified_offline_replay_files=len(replay_manifest),source_and_input_bindings=len(pre['source_and_input_sha256']),run_manifest_entries=len(manifest),
                protected_files=len(historical),unique_global_episode_reservations=len(consumed),content_reservations=len(current),
                assigned=len(schedule),attempted=len(attempted),unattempted=[c['id'] for c in schedule if c['id'] not in observed_ids],
                actual_full_offload='41/41',actual_kv='16384 cells, 40 layers, 1 slot, q8_0 K/V',startup_seconds=ready['startup_seconds'],
                sampled_measurements=len(samples),confirmed_owned_shutdown=cleanup['confirmed'])


if __name__=='__main__':
    if not __debug__: raise RuntimeError('assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    print(json.dumps(inspect(parser.parse_args().run.resolve()),indent=2))
