"""Optional, prospectively frozen Mac power guard for single-use readiness acquisitions."""
import argparse
import contextlib
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

VERSION='mac-ac-dual-assertion-v1'
PERIOD=2.0
MAX_GAP_NS=1_000_000_000
MAX_SAMPLE_SPAN_NS=100_000_000
TYPES=('PreventSystemSleep','PreventUserIdleSystemSleep')
HERE=Path(__file__).resolve().parent
EXT=HERE.parents[3]


class PowerStop(RuntimeError):
    pass


def write_file(path,obj):
    with path.open('x') as stream:
        json.dump(obj,stream,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())


def command(*args):
    return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT,timeout=8)


def clocks():
    # On Darwin CLOCK_UPTIME_RAW excludes sleep and CLOCK_MONOTONIC_RAW includes it.
    t0=time.clock_gettime_ns(time.CLOCK_UPTIME_RAW)
    wall=time.time_ns();continuous=time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW)
    t1=time.clock_gettime_ns(time.CLOCK_UPTIME_RAW)
    return dict(wall_ns=wall,uptime_ns=(t0+t1)//2,continuous_ns=continuous,sample_span_ns=t1-t0)


def rows_for_pid(assertions,pid):
    pattern=re.compile(rf'^\s*pid {pid}\(caffeinate\):.*?\b(PreventSystemSleep|PreventUserIdleSystemSleep)\b.*$',re.M)
    return {m[1]:m[0].strip() for m in pattern.finditer(assertions)}


def snapshot(child):
    battery=command('/usr/bin/pmset','-g','batt').splitlines()
    source=battery[0].strip() if battery else ''
    rows=rows_for_pid(command('/usr/bin/pmset','-g','assertions'),child.pid)
    return dict(**clocks(),power_source=source,assertions=rows,caffeinate_pid=child.pid,
                child_exit=child.poll())


def differences(start,end):
    wall=end['wall_ns']-start['wall_ns'];active=end['uptime_ns']-start['uptime_ns']
    continuous=end['continuous_ns']-start['continuous_ns']
    return dict(wall_ns=wall,active_ns=active,continuous_ns=continuous,
                wall_minus_uptime_ns=wall-active,continuous_minus_uptime_ns=continuous-active,
                wall_minus_continuous_ns=wall-continuous)


def defect(current,previous,baseline):
    if current['child_exit'] is not None:return 'owned caffeinate process exited'
    if current['power_source']!="Now drawing from 'AC Power'":return 'AC power missing or unverified'
    if set(current['assertions'])!=set(TYPES):return 'both owned power assertions are required'
    if not 0<=current['sample_span_ns']<=MAX_SAMPLE_SPAN_NS:return 'clock sampling interval is unreliable'
    for anchor in (previous,baseline):
        if anchor is None:continue
        delta=differences(anchor,current)
        if min(delta[k] for k in ('wall_ns','active_ns','continuous_ns'))<0:return 'clock moved backward'
        if abs(delta['continuous_minus_uptime_ns'])>=MAX_GAP_NS:return 'continuous/uptime gap reached one second'
        if abs(delta['wall_minus_uptime_ns'])>=MAX_GAP_NS or abs(delta['wall_minus_continuous_ns'])>=MAX_GAP_NS:
            return 'wall/monotonic gap reached one second'
    return None


class Guard:
    def __init__(self,output):
        self.output=output;self.lock=threading.Lock();self.done=threading.Event()
        self.child=None;self.thread=None;self.first=None;self.previous=None;self.failure=None;self.samples=0

    def checkpoint(self,label,*,raise_stop=True,observed=None):
        with self.lock:
            try:
                now=snapshot(self.child) if observed is None else observed
                issue=defect(now,self.previous,self.first)
                rec=dict(sequence=self.samples,label=label,**now,
                         since_prior=differences(self.previous,now) if self.previous else None,
                         since_start=differences(self.first,now) if self.first else None)
                if self.first is None:self.first=now
                self.previous=now
            except Exception as exc:
                issue='power/clock evidence unavailable: '+repr(exc)
                rec=dict(sequence=self.samples,label=label,wall_ns=time.time_ns())
            if issue and self.failure is None:
                self.failure=dict(sequence=self.samples,label=label,reason=issue)
            rec.update(detected_issue=issue,first_stop=self.failure)
            self.samples+=1
            try:
                with (self.output/'samples.jsonl').open('a') as stream:
                    stream.write(json.dumps(rec,allow_nan=False)+'\n');stream.flush();os.fsync(stream.fileno())
            except OSError as exc:
                if self.failure is None:self.failure=dict(sequence=rec['sequence'],label=label,reason='sample journal write failed: '+str(exc))
            if self.failure and raise_stop:raise PowerStop(str(self.failure))
            return self.failure

    def watch(self):
        while not self.done.wait(PERIOD):
            self.checkpoint('monitor',raise_stop=False)
            if self.failure:return

    @contextlib.contextmanager
    def session(self):
        self.output.mkdir(parents=True,exist_ok=False)
        owner=os.getpid()
        write_file(self.output/'intent.json',dict(version=VERSION,owner_pid=owner,sample_period_seconds=PERIOD,
            max_gap_ns=MAX_GAP_NS,max_sample_span_ns=MAX_SAMPLE_SPAN_NS,guard_sha256=sha(Path(__file__)),
            started_utc=datetime.now(timezone.utc).isoformat()))
        try:
            self.child=subprocess.Popen(['/usr/bin/caffeinate','-is','-w',str(owner)],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
            deadline=time.monotonic()+5
            # Powerd can publish the child rows a fraction of a second after spawn.
            while True:
                probe=snapshot(self.child)
                issue=defect(probe,None,None)
                if issue!='both owned power assertions are required' or time.monotonic()>=deadline:break
                time.sleep(.05)
            self.checkpoint('acquired',observed=probe)
            self.thread=threading.Thread(target=self.watch,name='power-guard-monitor',daemon=True);self.thread.start()
            yield self
        finally:
            primary=sys.exc_info()[1];self.done.set()
            if self.thread is not None:self.thread.join()
            if self.child is not None:
                self.checkpoint('before_release',raise_stop=False)
            cleaned=False;rows={};code=None;err=None
            try:
                if self.child is not None:
                    if self.child.poll() is None:self.child.terminate()
                    try:code=self.child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.child.kill();code=self.child.wait(timeout=5)
                    deadline=time.monotonic()+5
                    while True:
                        rows=rows_for_pid(command('/usr/bin/pmset','-g','assertions'),self.child.pid)
                        if not rows or time.monotonic()>=deadline:break
                        time.sleep(.05)
                    cleaned=not rows
                else:cleaned=True
            except Exception as exc:err=repr(exc)
            write_file(self.output/'release.json',dict(owner_pid=owner,caffeinate_pid=self.child.pid if self.child else None,
                returncode=code,owned_assertions_remaining=rows,release_confirmed=cleaned,cleanup_error=err,
                primary_error=repr(primary) if primary else None,first_stop=self.failure,samples=self.samples,
                ended_utc=datetime.now(timezone.utc).isoformat()))
            if primary is None:
                if not cleaned:raise PowerStop('power guard release not confirmed')
                if self.failure:raise PowerStop(str(self.failure))


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


class Integration:
    """Supply the two guard hooks to a private copy of the reviewed operator."""
    def __init__(self,collect_schedule):self.core=collect_schedule;self.guard=None

    @contextlib.contextmanager
    def assertion(self,run):
        self.guard=Guard(run/'power-guard')
        try:
            with self.guard.session():
                initial=self.guard.first;pid=self.guard.child.pid
                write_file(run/'idle-assertion.json',dict(owner_pid=os.getpid(),caffeinate_pid=pid,
                           assertion=initial['assertions']['PreventUserIdleSystemSleep'],guard_version=VERSION))
                yield lambda:self.guard.checkpoint('operator_boundary')
        finally:
            release=run/'power-guard/release.json'
            if not release.is_file():
                result={}
            else:
                result=json.loads(release.read_bytes())
            if result.get('release_confirmed') and result.get('caffeinate_pid') is not None:
                write_file(run/'idle-assertion-ended.json',dict(pid=result['caffeinate_pid'],
                           returncode=result['returncode'],confirmed=result['release_confirmed'],guard_version=VERSION))

    def schedule(self,cases,before,execute,save,*args,**kwargs):
        if self.guard is None:raise PowerStop('power assertion never acquired')
        def guarded_before(case):
            self.guard.checkpoint('admission/'+case['id'])
            before(case)
        def guarded_execute(case):
            self.guard.checkpoint('before_execute/'+case['id'])
            return execute(case)
        def guarded_save(index,episode,report,records):
            issue=self.guard.checkpoint('after_episode/'+report['case_id'],raise_stop=False)
            if issue:
                report.update(collection_must_stop=True,power_guard_stop=issue)
            save(index,episode,report,records)
        return self.core(cases,guarded_before,guarded_execute,guarded_save,*args,**kwargs)


def engine():
    sys.path.insert(0,str(EXT/'scripts'))
    path=EXT/'scripts/poc_mac_readiness.py'
    spec=importlib.util.spec_from_file_location('_prospective_power_guard_operator',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    guard=Integration(module.collect_schedule)
    module.idle_assertion=guard.assertion;module.collect_schedule=guard.schedule
    return module


def guarded_stage(op,name):
    if not re.fullmatch(r'readiness_[a-z0-9_]+',name):raise ValueError('registered repository readiness adapter name required')
    module=importlib.import_module('shortcut_study.poc.'+name)
    path=Path(module.__file__).resolve()
    if path.parent!=EXT/'src/shortcut_study/poc':raise ValueError('stage source outside repository')
    labels={'readiness_contract_mechanisms':'mechanisms','readiness_families':'families','readiness_notices':'notices'}
    if name=='readiness_mechanisms':
        raise ValueError('superseded one-shot stage')
    if name in labels:
        contract=importlib.import_module('poc_mac_readiness_contract')
        stage=contract.stage_for(labels[name])
    else:
        stage=module.make_stage(op)
    return replace(stage,scientific_inputs=tuple(dict.fromkeys([*stage.scientific_inputs,path,
                   Path(__file__).resolve(),HERE/'test_power_guard.py'])))


def require_guarded_freeze(op,stage):
    bindings=op.read(op.BASE/stage.namespace/'precollection.json')['source_and_input_sha256']
    for path in (Path(__file__).resolve(),HERE/'test_power_guard.py'):
        if bindings.get(str(path.relative_to(op.ROOT)))!=sha(path):
            raise ValueError('requires a new prospective freeze binding the exact power guard and its tests')


def preflight(output,seconds):
    output.mkdir(parents=True,exist_ok=False)
    operator=engine()
    case=dict(id='cpu-preflight',mechanism='synthetic',present=False)
    def compute(assignment):
        episode=output/assignment['id']
        episode.mkdir()
        value=b'local CPU preflight'
        start=time.monotonic()
        while time.monotonic()-start < seconds:
            for _ in range(1000):
                value=hashlib.sha256(value).digest()
            time.sleep(.05)
        write_file(episode/'synthetic-work.json',dict(classification='no-model CPU preflight',model_requests=0,
                   elapsed_active_seconds=time.monotonic()-start,checksum=value.hex()))
        return episode
    def assess(episode):
        return dict(case_id=episode.name,mechanism='synthetic',present=False,observation_status='reconciled',
                    collection_must_stop=False)
    def save(index,episode,report,records):
        write_file(episode/'preflight-assessment.json',report)
    with operator.idle_assertion(output) as check:
        records,error=operator.collect_schedule([case],lambda _:check(),compute,save,assessor=assess,
                         request_counts=lambda _:dict(attempted=False,model_requests=0))
        if error:
            raise PowerStop(error)
        check()
    write_file(output/'preflight-summary.json',dict(classification='no-model host preflight',records=records,
               power_guard_sha256=sha(Path(__file__)),tests_sha256=sha(HERE/'test_power_guard.py')))


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    f=sub.add_parser('preflight');f.add_argument('--output',type=Path,required=True)
    for action,parameter in [('prepare','--plan'),('collect','--review')]:
        f=sub.add_parser(action);f.add_argument('--adapter',required=True);f.add_argument(parameter,type=Path,required=True)
    args=p.parse_args()
    if args.action=='preflight':preflight(args.output,3.);return 0
    op=engine();stage=guarded_stage(op,args.adapter)
    if args.action=='prepare':print(op.prepare(stage,args.plan));return 0
    require_guarded_freeze(op,stage)
    return op.collect(stage,args.review)


if __name__=='__main__':raise SystemExit(main())
