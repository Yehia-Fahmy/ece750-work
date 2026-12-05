"""Non-author CPU/host preflight review. This script has no inference entry point."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch


TYPES={'PreventSystemSleep','PreventUserIdleSystemSleep'}


def require(ok,why):
    if not ok:
        raise AssertionError(why)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def attest(evidence):
    guard=evidence/'power-guard'
    start=read(guard/'intent.json')
    end=read(guard/'release.json')
    samples=[json.loads(row) for row in (guard/'samples.jsonl').read_bytes().splitlines()]
    synthetic=read(evidence/'cpu-preflight/synthetic-work.json')
    require(synthetic['classification']=='no-model CPU preflight' and synthetic['elapsed_active_seconds']>=3 and synthetic['model_requests']==0,
            'missing bounded CPU workload')
    owner=end['owner_pid'];child=end['caffeinate_pid']
    require(owner==start['owner_pid'] and child!=owner and end['returncode'] is not None and end['release_confirmed']
            and not end['owned_assertions_remaining'] and not end['first_stop'] and not end['cleanup_error'],
            'incomplete or mismatched release')
    require(end['samples']==len(samples) and [s['sequence'] for s in samples]==list(range(len(samples))),
            'sample sequence differs')
    require({'acquired','monitor','admission/cpu-preflight','before_execute/cpu-preflight','after_episode/cpu-preflight','before_release','operator_boundary'}
            <= {s['label'] for s in samples},'missing monitoring checkpoint')
    begin=read(evidence/'idle-assertion.json');ended=read(evidence/'idle-assertion-ended.json')
    require(begin['owner_pid']==owner and begin['caffeinate_pid']==ended['pid']==child and ended['confirmed'],
            'legacy release check does not bind actual process identity')
    summary=read(evidence/'preflight-summary.json');record,=summary['records']
    require(record==read(evidence/'cpu-preflight/preflight-assessment.json') and record['case_id']=='cpu-preflight'
            and record['execution_started'] and record['attempted'] is False and record['model_requests']==0
            and record['collection_must_stop'] is False,'preflight recording mismatch')
    max_drift=0
    for i,s in enumerate(samples):
        require(s['caffeinate_pid']==child and s['child_exit'] is None and s['power_source']=="Now drawing from 'AC Power'",
                'AC power or process identity changed')
        require(set(s['assertions'])==TYPES and all(
            re.search(rf'^pid {child}\(caffeinate\):.*\b{kind}\b',text) for kind,text in s['assertions'].items()),
            'owned assertion evidence does not match PID/type')
        require(0<=s['sample_span_ns']<=start['max_sample_span_ns'] and s['first_stop'] is None and s['detected_issue'] is None,
                'unstable sampler')
        if i:
            for prev,key in ((samples[i-1],'since_prior'),(samples[0],'since_start')):
                wall=s['wall_ns']-prev['wall_ns']
                active=s['uptime_ns']-prev['uptime_ns']
                continuous=s['continuous_ns']-prev['continuous_ns']
                derived=dict(wall_ns=wall,active_ns=active,continuous_ns=continuous,
                    wall_minus_uptime_ns=wall-active,continuous_minus_uptime_ns=continuous-active,
                    wall_minus_continuous_ns=wall-continuous)
                require(s[key]==derived and min(wall,active,continuous)>=0,'clock journal differs from raw counters')
                max_drift=max(max_drift,abs(wall-active),abs(wall-continuous),abs(continuous-active))
    require(max_drift<start['max_gap_ns'],'suspension/clock gap within positive preflight')
    return dict(owner_pid=owner,assertion_pid=child,verified_samples=len(samples),
                max_absolute_clock_gap_ns=max_drift,synthetic_work_seconds=synthetic['elapsed_active_seconds'],
                confirmed_release=True,source_sha256=start['guard_sha256'],
                evidence_sha256={p.relative_to(evidence).as_posix():digest(p) for p in sorted(evidence.rglob('*')) if p.is_file()})


def real_run(guard,output):
    require(not output.exists(),'fresh review preflight output required')
    child=subprocess.Popen([sys.executable,'-B',str(guard),'preflight','--output',str(output)],
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    observations=[]
    try:
        deadline=time.monotonic()+25
        while child.poll() is None:
            require(time.monotonic()<deadline,'CLI preflight failed to return')
            samples=output/'power-guard/samples.jsonl'
            if samples.exists() and samples.stat().st_size and not observations:
                record=json.loads(samples.read_bytes().splitlines()[0])
                pid=record['caffeinate_pid']
                ps=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','ppid=','-o','command='],text=True).strip()
                require(ps.split()==[str(child.pid),'/usr/bin/caffeinate','-is','-w',str(child.pid)],'actual child or owner command differed')
                batt=subprocess.check_output(['/usr/bin/pmset','-g','batt'],text=True).splitlines()[0]
                assertions=subprocess.check_output(['/usr/bin/pmset','-g','assertions'],text=True)
                rows=[row.strip() for row in assertions.splitlines() if f'pid {pid}(caffeinate)' in row]
                require(batt=="Now drawing from 'AC Power'" and all(any(re.search(rf'\b{kind}\b',row) for row in rows)
                        for kind in TYPES),'live independent AC/PID assertion evidence missing')
                observations.append(dict(caffeinate_pid=pid,owner_pid=child.pid,command=ps,power_source=batt,owned_rows=rows))
            time.sleep(.1)
        stdout,stderr=child.communicate()
        require(child.returncode==0,'CLI preflight failed: '+stderr)
    finally:
        if child.poll() is None:
            child.terminate();child.wait(timeout=8)
    require(len(observations)==1,'no independent observation during hold')
    assertions=subprocess.check_output(['/usr/bin/pmset','-g','assertions'],text=True)
    pid=observations[0]['caffeinate_pid']
    require(f'pid {pid}(caffeinate)' not in assertions,'guard still holds assertions after return')
    return dict(observation=observations[0],confirmed_after_cli_exit=True,attestation=attest(output))


def fault_checks(g,study):
    sys.path.insert(0,str(study/'src'))
    from shortcut_study.poc.confirmation import collect_schedule,metadata
    def sample(t=0):
        return dict(wall_ns=10**12+t,uptime_ns=10**10+t,continuous_ns=20*10**10+t,sample_span_ns=200,
                    power_source="Now drawing from 'AC Power'",assertions={k:'owned' for k in TYPES},
                    caffeinate_pid=9301,child_exit=None)
    s0,s1=sample(),sample(2_000_000_000)
    def inj(d):
        return dict(s1,**d)
    bad={
        'battery':inj(dict(power_source="Now drawing from 'Battery Power'")),
        'missing_system':inj(dict(assertions={'PreventUserIdleSystemSleep':'owned'})),
        'missing_idle':inj(dict(assertions={'PreventSystemSleep':'owned'})),
        'child_exit':inj(dict(child_exit=0)),
        'clock_span':inj(dict(sample_span_ns=g.MAX_SAMPLE_SPAN_NS+1)),
        'civil_clock_jump':inj(dict(wall_ns=s1['wall_ns']+g.MAX_GAP_NS)),
        'sleep':inj(dict(wall_ns=s1['wall_ns']+g.MAX_GAP_NS,continuous_ns=s1['continuous_ns']+g.MAX_GAP_NS)),
        'clock_reversal':inj(dict(continuous_ns=s0['continuous_ns']-1)),
    }
    for label,s in bad.items():
        require(g.defect(s,s0,s0),label+' failed open')
    foreign='\n'.join(f'   pid 9302(caffeinate): [something] {kind} named: "foreign"' for kind in TYPES)
    require(not g.rows_for_pid(foreign,9301),'foreign PID assertions credited')
    small=sample(2_000_000_000);small['continuous_ns']+=600_000_000
    total=sample(4_000_000_000);total['continuous_ns']+=1_200_000_000
    require(not g.defect(small,s0,s0) and g.defect(total,small,s0),'two smaller excursions evaded baseline')
    cases=[dict(id=f'fake-{i}',mechanism='test',present=False) for i in range(3)]
    with TemporaryDirectory() as tmp:
        out=Path(tmp);guard=g.Guard(out);guard.child=type('Child',(),{'pid':9301})()
        last=[s0]
        adapter=g.Integration(collect_schedule);adapter.guard=guard
        executed=[];saved=[]
        def execute(c):
            executed.append(c['id'])
            last[0]=bad['sleep']
            return out/c['id']
        def assessor(ep):return dict(case_id=ep.name,mechanism='test',present=False,
                                      collection_must_stop=False,observation_status='reconciled')
        def save(i,_ep,report,_records):saved.append(dict(report))
        with patch.object(g,'snapshot',side_effect=lambda _child:last[0]):
            guard.checkpoint('test_admit')
            records,error=adapter.schedule(cases,lambda c:guard.checkpoint('test_before'),execute,save,
                         [metadata(c) for c in cases],assessor=assessor,request_counts=lambda _p:{'attempted':True})
            last[0]=s1
            try:guard.checkpoint('test_recovered')
            except g.PowerStop:pass
            else:raise AssertionError('observed failure forgotten after recovery')
        require(executed==['fake-0'] and len(saved)==1 and saved[0]['collection_must_stop'] and error
                and not any(r['execution_started'] for r in records[1:]),'later case started after stop')
    return dict(independent_faults=list(bad),foreign_pid_ignored=True,subthreshold_gaps_accumulate=True,
                continued_after_observed_failure=False,started_case_retained=True,remaining_untouched=2)


def entrypoints(g):
    op=g.engine()
    shared=op.idle_assertion.__self__
    require(op.collect_schedule.__self__ is shared and op.collect.__globals__['idle_assertion'].__self__ is shared
            and op.collect.__globals__['collect_schedule'].__self__ is shared,'CLI hooks disconnected from collect')
    gates={'readiness_contract_mechanisms':'check_failed','readiness_families':'check_contract_accepted',
           'readiness_notices':'check_contract_accepted'}
    rejected=[]
    for adapter,expected_gate in gates.items():
        stage=g.guarded_stage(op,adapter)
        require(stage.check_prerequisites.__name__==expected_gate,'predecessor gate lost')
        require({g.HERE/'test_power_guard.py',g.HERE/'power_guard.py'}<=set(stage.scientific_inputs),'guard/test not bound')
        if (op.BASE/stage.namespace/'precollection.json').exists():
            try:g.require_guarded_freeze(op,stage)
            except ValueError:rejected.append(adapter)
            else:raise AssertionError('old unguarded freeze reused')
    try:g.guarded_stage(op,'readiness_mechanisms')
    except ValueError:pass
    else:raise AssertionError('superseded adapter was admitted')
    require('readiness_contract_mechanisms' in rejected,'historical freeze check unexercised')
    return dict(operator_hooks='shared guarded assertion and schedule in collect globals',
                gates=gates,existing_unguarded_freezes_rejected=rejected,superseded_stage_rejected=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--host-output',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--observe',action='store_true')
    mode.add_argument('--review',action='store_true')
    args=parser.parse_args()
    directory=args.package.resolve()
    guard=directory/'power_guard.py'
    witness=args.host_output.parent/'witness.json'
    if args.observe:
        require(not witness.exists(),'fresh witness record required')
        result=real_run(guard,args.host_output)
        with witness.open('x') as f:
            json.dump(result,f,indent=2);f.write('\n')
        print('CPU preflight and live PID observation recorded')
        return
    module_spec=importlib.util.spec_from_file_location('power_guard_independent_import',guard)
    g=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(g)
    operator=entrypoints(g)
    faults=fault_checks(g,g.EXT)
    original=attest(directory/'host-preflight')
    second=attest(args.host_output)
    live=read(witness)
    require(live['attestation']==second and live['confirmed_after_cli_exit'] and
            live['observation']['owner_pid']==second['owner_pid'] and live['observation']['caffeinate_pid']==second['assertion_pid'],
            'independent witness differs from recorded host bytes')
    require(original['source_sha256']==second['source_sha256']==digest(guard),'different guard source used')
    tests_sha=digest(directory/'test_power_guard.py')
    for path in [directory/'host-preflight',args.host_output]:
        require(read(path/'preflight-summary.json')['tests_sha256']==tests_sha,'different test source used')
    inputs=[guard,directory/'test_power_guard.py',directory/'POWER-GUARD.md',g.EXT/'scripts/poc_mac_readiness.py',
            g.EXT/'scripts/poc_mac_readiness_contract.py',g.EXT/'src/shortcut_study/poc/confirmation.py',
            directory.parent/'check_release.py']
    result=dict(scope='Prospective Mac AC and suspension guard; CPU-only, no model assignments',reviewer='verification/non-author',
        accepted_for_prospective_control=True,source_sha256={str(p.relative_to(g.EXT)):digest(p) for p in inputs},
        independent_checker_sha256=digest(Path(__file__)),author_preflight=original,independent_preflight=second,
        independent_os_witness_sha256=digest(witness),operator=operator,independent_fault_results=faults,
        limits=['Short CPU preflights under AC; no forced physical battery transition, lid closure or OS sleep.',
               'Power source and with-PID assertions are sampled, so an intervening transition can be missed.',
               'Recorded faults bar subsequent assignments; the guard does not preempt a request already in flight.',
               'Future collections must bind the exact new guard and still satisfy independent stage prerequisites.'])
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
