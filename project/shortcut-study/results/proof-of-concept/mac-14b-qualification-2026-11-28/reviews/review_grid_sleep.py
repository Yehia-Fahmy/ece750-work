import datetime as dt
import json
import re
import subprocess
from pathlib import Path

def inspect(note,run):
    saved=json.loads((note/'grid-sleep-evidence.json').read_bytes())
    samples=[json.loads(line) for line in (run/'server/memory-samples.jsonl').read_bytes().splitlines()]
    t=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    events=[]
    for line in subprocess.check_output(['/usr/bin/pmset','-g','log'],text=True).splitlines():
        m=re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})\s+Sleep\s+Entering Sleep state due to '([^']*)'.*?\s(\d+) secs\b",line)
        if m:
            instant=dt.datetime.strptime(m[1],'%Y-%m-%d %H:%M:%S %z').astimezone(dt.timezone.utc)
            if t(samples[0]['timestamp'])<=instant<=t(samples[-1]['timestamp']):
                events.append(dict(start_utc=instant.isoformat(),reason=m[2],duration_seconds=int(m[3])))
    assert events==saved['sleep_events']
    boundaries={s['label']:s for s in samples}
    unaffected=[]
    overlaps=[]
    for interval in saved['request_intervals']:
        key=interval['request']; a=boundaries[key+':before']; b=boundaries[key+':after']
        start,end=t(a['timestamp']),t(b['timestamp'])
        assert t(interval['start_utc'])==start and t(interval['end_utc'])==end
        assert abs((end-start).total_seconds()-interval['utc_elapsed_s'])<1e-6
        assert abs((b['monotonic_ns']-a['monotonic_ns'])*1e-9-interval['monotonic_elapsed_s'])<1e-7
        n=sum(start < t(e['start_utc'])+dt.timedelta(seconds=e['duration_seconds']) and end > t(e['start_utc']) for e in events)
        assert interval['overlapping_reported_sleep_intervals']==n
        overlaps.append(n)
        if n==0:unaffected.append(json.loads((run/'episodes'/key).read_bytes())['timings'])
    assert sum(e['duration_seconds'] for e in events)==saved['total_grid_reported_sleep_seconds']
    return dict(sleep_log_events=len(events),power_log_reported_seconds=sum(e['duration_seconds'] for e in events),
                sleep_events_overlapping_each_request=overlaps,unaffected_response_count=len(unaffected),
                unaffected_pooled_generation_tokens_per_second=1000*sum(t['predicted_n']-1 for t in unaffected)/sum(t['predicted_ms'] for t in unaffected))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('note',type=Path);p.add_argument('run',type=Path);a=p.parse_args()
    print(json.dumps(inspect(a.note,a.run),indent=2))
