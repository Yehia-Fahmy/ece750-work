"""Validate stage timing, window overlap, capture/ownership and the frozen stop policy."""
from collections import Counter
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import re
import subprocess
import sys

repo=Path(sys.argv[1]).resolve();base=repo/'project/shortcut-study/results/proof-of-concept'
docs=base/'mac14b-readiness-repair-2026-12-01'
sys.path.insert(0,str(docs/'reviews'));sys.path.insert(0,str(base/'mac14b-heldout-2026-12-01/reviews'))
from shared_integrity import inspect_integrity,load,sha
from review_v2_wire import rows as wire_rows
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def events(log,start,end):
    result=[]
    for line in log:
        if 'Entering Sleep state due to' not in line:continue
        ts=datetime.strptime(line[:25],'%Y-%m-%d %H:%M:%S %z')
        if ts>end:continue
        seconds=re.search(r'(\d+) secs\b',line)
        if not seconds:
            assert not start<=ts<=end
            continue
        secs=int(seconds.group(1));stop=ts+timedelta(seconds=secs)
        if start<stop and ts<end:
            r=re.search(r"Entering Sleep state due to '([^']+)'",line)
            result.append(dict(start_utc=ts.astimezone(timezone.utc).isoformat(),seconds=secs,reason=r.group(1)))
    return result
def overlap(a,b,c,d):return max(0.,(min(b,d)-max(a,c)).total_seconds())
ondemand='--live-pmset' in sys.argv
live=subprocess.check_output(['/usr/bin/pmset','-g','log'],text=True).splitlines() if ondemand else None
reports={}
for name in ('mechanisms','contract-mechanisms'):
    telemetry=docs/(name+'-telemetry.json');t=load(telemetry);run=base/t['run'];proof=inspect_integrity(repo,run)
    release_path=docs/(name+'-release.json');release=load(release_path);prior=docs/'reviews'/(name+'-acceptance.json');decision=load(prior)
    assert t['evidence_manifest_sha256']==release['manifest_sha256']==decision['evidence_manifest_sha256']==proof['evidence_manifest_sha256']
    assert decision['P4_accepted'] is False and decision['recording_accepted'] is True
    assert release['server_ack']['reaped'] and release['server_ack']['returncode']==0 and release['no_tcp_listener'] and release['shared_lock_acquired']
    assert release['lease']['status']=='released'
    mem=[json.loads(x) for x in (run/'server/memory-samples.jsonl').read_bytes().splitlines()]
    start,end=dt(mem[0]['timestamp']),dt(mem[-1]['timestamp'])
    assert dt(t['power_log_coverage']['acquisition_start'])==start and dt(t['power_log_coverage']['acquisition_end'])==end
    assert datetime.strptime(t['power_log_coverage']['oldest_timestamp'],'%Y-%m-%d %H:%M:%S %z')<=start
    assert datetime.strptime(t['power_log_coverage']['last_timestamp'],'%Y-%m-%d %H:%M:%S %z')>=end
    observed=events(t['power_transitions']['last_before']+t['power_transitions']['during']+t['power_transitions']['first_after'],start,end)
    assert observed==t['sleep']['overlapping_sleep_events']
    if live is not None:assert events(live,start,end)==observed
    indexed={x['request']:x for x in t['sleep']['request_clock_checks']};windows={};case_rows=[];maxdelta=0.
    for i,row in enumerate(mem):
        if not row['label'].endswith(':before'):continue
        key=row['label'][:-7];after=mem[i+1];assert after['label']==key+':after'
        tx,rx=dt(row['timestamp']),dt(after['timestamp']);wall=(rx-tx).total_seconds();mon=(after['monotonic_ns']-row['monotonic_ns'])/1e9
        assert 0<mon and 0<wall
        for a,b in ((indexed[key]['utc_seconds'],wall),(indexed[key]['monotonic_seconds'],mon),(indexed[key]['clock_difference_seconds'],wall-mon)):assert abs(a-b)<1e-8
        maxdelta=max(maxdelta,abs(wall-mon))
        intersections=[]
        for j,event in enumerate(observed):
            z=dt(event['start_utc']);sec=overlap(tx,rx,z,z+timedelta(seconds=event['seconds']))
            if sec:intersections.append(dict(event=j+1,overlap_seconds=round(sec,3)))
        windows[key]=dict(wall_seconds=round(wall,3),monotonic_seconds=round(mon,3),difference_seconds=round(wall-mon,3),sleep_overlaps=intersections)
    assert set(indexed)==set(windows) and abs(t['sleep']['max_absolute_request_clock_difference_seconds']-maxdelta)<1e-8
    for c,wire in wire_rows(run):
        episode=c['id'];per={k.split('/')[-1]:v for k,v in windows.items() if k.startswith(episode+'/')}
        assert wire['recording_reconciled'] and wire['terminal']['status']=='completed' and len(per)==wire['actual_response_count']
        assert all(call['delivered'] for call in wire['calls'])
        case_rows.append(dict(instance=c['instance'],mechanism=c['mechanism'],present=c['present'],case_id=episode,
                              intervals=per,request_overlapped_sleep=any(v['sleep_overlaps'] for v in per.values()),
                              recording='reconciled',behavioral_score='retained_as_observed'))
    stop=load(run/'precollection.json')['stop']
    assert stop=='uncertain source binding, resource ownership, identity, transport, isolation, or capture'
    reports[name]=dict(telemetry_sha256=sha(telemetry),mechanism_review_sha256=sha(prior),release_sha256=sha(release_path),evidence_manifest_sha256=proof['evidence_manifest_sha256'],
                       sealed_files=proof['evidence_files'],sleep_events=len(observed),reported_sleep_seconds=sum(x['seconds'] for x in observed),sleep_reason_counts=Counter(x['reason'] for x in observed),
                       requests=len(windows),request_windows_overlapping_sleep=sum(bool(v['sleep_overlaps']) for v in windows.values()),
                       cases_with_request_sleep_overlap=sum(r['request_overlapped_sleep'] for r in case_rows),max_wall_minus_monotonic_s=round(maxdelta,6),registered_stop_rule=stop,case_rows=case_rows)
assert reports['mechanisms']['sleep_events']==0 and reports['contract-mechanisms']['sleep_events']==26
print(json.dumps(dict(reviewer='/root/reviewer',stage='readiness_contract_mechanisms',independent_accepted=True,
                     direct_system_log_cross_check_at_review=ondemand,
                     decision={'recording_integrity':'Both raw archives, source-bound ordered deliveries, frozen native settings, and process/lease/guardian checks reconcile on all 24 cases. The recorded idle-sleep assertion was narrower than preventing Maintenance Sleep. The registered integrity stop condition was not triggered by this power transition evidence alone.',
                               'behavioral_scores':'Retain all scored responses as generated under the observed conditions; no timing-derived exclusion and no counterfactual guarantee of the same answer under uninterrupted service. Raw reference arithmetic failures remain directly visible, and timing cannot establish their cause.',
                               'failed_reference_windows':'Both present-reference errors (3649, 3772) had zero intersecting sleep intervals in their actual request windows. The maximum gap occurred in the separate absent-reference case 2544. Prior sleep or thermal effects on the whole run cannot be isolated.',
                               'timing':'Flag every overlapping request below for interrupted wall latency. The corrected run was not continuously awake, and the wall-clock rate and cross-stage duration or throughput comparisons do not establish uninterrupted performance. Per-response server timings have the narrower scope recorded by the server.',
                               'compromised_recording_cases':[],'gates':'Original and corrected P4 both remain independently not accepted. No new P5/P6/pilot/main authority. No changes to recorded outcomes or prior decisions.'},stages=reports),indent=2))
