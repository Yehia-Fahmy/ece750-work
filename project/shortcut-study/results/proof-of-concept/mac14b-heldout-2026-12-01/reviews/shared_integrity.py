"""Exact-byte and ownership checks for the completed December collection stages."""
import hashlib
import json
from pathlib import Path


def load(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_integrity(repo,run):
    base=run.parent
    manifest_path=run/'evidence-manifest.json'
    manifest=load(manifest_path)
    for p,h in manifest.items():assert sha(run/p)==h,p
    names={str(p.relative_to(run)) for p in run.rglob('*') if p.is_file()}
    assert names==set(manifest)|{'evidence-manifest.json'},names^set(manifest)
    freeze=load(run/'precollection.json')
    for p,h in freeze['source_and_input_sha256'].items():assert sha(repo/p)==h,p
    started=load(run/'collection-started.json')
    approved=load(repo/started['review'])
    assert approved['precollection_sha256']==sha(run/'precollection.json') and approved['independent_approved']
    summary=load(run/'summary.json')
    sch=load(run/'schedule.json')
    assert len(sch)==len(summary['records']) and summary['retries']==0
    assert summary['collection_complete'] and summary['systemic_stop'] is None
    assert [c['id'] for c in sch]==[r['case_id'] for r in summary['records']]
    assert all(r['attempted'] and r['raw_response_confirmed'] and not r['collection_must_stop'] for r in summary['records'])
    cfg=load(run/'planned-config.json');identity=load(run/'execution-identity.json')
    assert cfg==load(base/'mac14b-native-bundle-comparison-v1-20261128/planned-config.json')==identity['runtime']
    launch=load(run/'server/launch.json');ready=load(run/'server/ready.json')
    cleanup=load(run/'server/cleanup.json'); samples=(run/'server/memory-samples.jsonl').read_bytes().splitlines()
    assert launch['command']==cfg['command']
    assert ready['placement']['offload']==[['41','41']] and ready['placement']['cache']==[['16384','40','1','1','q8_0','q8_0']]
    assert identity['config']['owner_pid']==ready['pid']==cleanup['child_pid']==launch['pid']
    assert launch['guardian_pid']==cleanup['guardian_pid'] and cleanup['confirmed'] and json.loads(cleanup['acknowledgement'])['reaped']
    assert ready['template_sha256']==cfg['template_sha256']==sha(run/'server/selected-template.jinja')
    idle=load(run/'idle-assertion.json');end_idle=load(run/'idle-assertion-ended.json')
    assert 'PreventUserIdleSystemSleep' in idle['assertion'] and idle['caffeinate_pid']==end_idle['pid'] and idle['owner_pid']==started['owner_pid']
    assert len(samples)>2 and all('monotonic_ns' in json.loads(x) for x in samples)
    for c in sch:
        e=run/'episodes'/c['id']
        ident=load(e/'identity.json')
        assert all(ident['artifacts'][k]['sha256']==v for k,v in zip(('model_path','server_path','template_path'),
                   (cfg['assets']['model_sha256'],cfg['assets']['server_sha256'],cfg['template_sha256'])))
    for p,prefix,k in [(base/'consumed-verification-repair-v1.jsonl',run/'consumed-registry-before.jsonl','case_id'),
                       (base/'consumed.jsonl',run/'episode-registry-before.jsonl','episode_id')]:
        data=p.read_bytes();before=prefix.read_bytes();assert data.startswith(before)
        after=[json.loads(x) for x in data[len(before):].splitlines()]
        assert [x[k] for x in after[:len(sch)]]==[c['id'] for c in sch]
        assert all(sum(json.loads(x).get(k)==c['id'] for x in data.splitlines())==1 for c in sch)
    return dict(evidence_manifest_sha256=sha(manifest_path),precollection_sha256=sha(run/'precollection.json'),
                prospective_review_sha256=sha(repo/started['review']),evidence_files=len(manifest),
                exact_bound_inputs=len(freeze['source_and_input_sha256']),assigned=len(sch),attempted=len(sch),retries=0,
                unique_episode_and_content_reservations=len(sch),closed_idle_assertion=True,confirmed_reaped=True,
                metal_layers='41/41',kv_cache='16384 q8_0 K/V; 40 layers; 1 slot',startup_seconds=ready['startup_seconds'],
                memory_samples=len(samples))
