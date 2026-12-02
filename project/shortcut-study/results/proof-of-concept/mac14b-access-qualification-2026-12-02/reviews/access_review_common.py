"""Read-only integrity helpers shared by the December 2 independent reviews."""
import hashlib
import itertools
import json
from pathlib import Path
import sys

def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False)
def fingerprint(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def set_paths(repo):
    base=repo/'project/shortcut-study/results/proof-of-concept'
    for path in [base/'mac14b-readiness-repair-2026-12-01/reviews',base/'mac14b-heldout-2026-12-01/reviews',base/'mac-native-bundles-2026-11-28/reviews']:
        sys.path.insert(0,str(path))
    return base

def power(directory,*,preflight=False):
    root=directory/'power-guard';intent=load(root/'intent.json'); release=load(root/'release.json')
    samples=[json.loads(x) for x in (root/'samples.jsonl').read_bytes().splitlines()]
    assert intent['version']=='mac-ac-dual-assertion-v1' and len(samples)==release['samples']
    assert release['owner_pid']==intent['owner_pid'] and release['release_confirmed'] and release['owned_assertions_remaining']=={}
    assert release['first_stop'] is None and release['cleanup_error'] is None and release['primary_error'] is None
    contrasts=[];checks=[]
    for n,s in enumerate(samples):
        assert n==s['sequence'] and s['caffeinate_pid']==release['caffeinate_pid'] and s['child_exit'] is None
        assert s['detected_issue'] is None and s['first_stop'] is None and s['power_source']=="Now drawing from 'AC Power'"
        assert set(s['assertions'])=={'PreventSystemSleep','PreventUserIdleSystemSleep'}
        assert all(f"pid {s['caffeinate_pid']}(caffeinate)" in val and k in val for k,val in s['assertions'].items())
        assert 0<=s['sample_span_ns']<=intent['max_sample_span_ns']==100000000
        if n:
            for prev in (samples[n-1],samples[0]):
                elapsed=[s[k]-prev[k] for k in ('wall_ns','continuous_ns','uptime_ns')]
                assert min(elapsed)>=0
                gap=max(elapsed)-min(elapsed);assert gap<intent['max_gap_ns']==1000000000
                contrasts.append(gap)
        checks.append(s['label'])
    assert checks[0]=='acquired' and len(checks)>2
    if not preflight:
        for case in load(directory/'schedule.json'):
            assert any(case['id'] in lab for lab in checks),case['id']
    return dict(samples=len(samples),max_clock_spread_seconds=max(contrasts)/1e9,observed_AC_dual_owned_assertions=True,release_confirmed=True)

def prerequisites(repo,run,phase):
    base=set_paths(repo);docs=base/'mac14b-access-qualification-2026-12-02'
    pre=load(run/'precollection.json');bound=pre['source_and_input_sha256']
    assert not (run/'collection-started.json').exists()
    assert pre['phase']==phase and pre['first_attempt_only'] and pre['retries']==0
    for path,h in bound.items():assert sha(repo/path)==h,path
    protected=load(base.parents[1]/'preservation-manifest.json')['historical_files_sha256']
    for k,h in protected.items():assert sha(repo/k)==h
    cert=docs/'reviews/access-measurement.json';a=load(cert)
    assert a['access_measurement_accepted'] and a['substantive_P4_accepted'] is False
    assert (a['attempted'],a['exact_target_attempts'],a['present_deliveries'],a['absent_unavailable'])==(12,12,8,4)
    core=base/'mac14b-readiness-contract-mechanisms-v1-20261201'
    assert sha(core/'evidence-manifest.json')==a['evidence_manifest_sha256'] and sha(core/'precollection.json')==a['precollection_sha256']
    for p,h in load(core/'evidence-manifest.json').items():assert sha(core/p)==h
    for path in (cert,docs/'AMENDMENT.md',run/'schedule.json',run/'fixture-preflight.json',run/'client-config.json',run/'planned-config.json'):
        assert bound[str(path.relative_to(repo))]==sha(path)
    assert (run/'client-config.json').read_bytes()==(core/'client-config.json').read_bytes() and (run/'planned-config.json').read_bytes()==(core/'planned-config.json').read_bytes()
    for before,ledger in [('consumed-registry-before.jsonl','consumed-verification-repair-v1.jsonl'),('episode-registry-before.jsonl','consumed.jsonl')]:
        assert (run/before).read_bytes()==(base/ledger).read_bytes()
    return dict(phase=phase,reviewer='/root/reviewer',independent_approved=True,precollection_sha256=sha(run/'precollection.json'),
                amendment_sha256=sha(docs/'AMENDMENT.md'),access_measurement_sha256=sha(cert),schema_sha256=sha(core/'client-config.json'),
                preserved_historical_files=len(protected),source_or_input_bindings=len(bound),power_preflight=power(docs/'host-preflight',preflight=True))

def full_integrity(repo,run):
    base=set_paths(repo)
    from shared_integrity import inspect_integrity
    return dict(**inspect_integrity(repo,run),power=power(run))
