"""Read a sealed Mac stage and report performance and time-bounded sleep evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess


BASE = Path(__file__).resolve().parent.parent


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(run, power_log):
    manifest_path = run/'evidence-manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    expected = {str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p != manifest_path}
    if not expected or manifest != expected:
        raise ValueError('sealed raw evidence inventory or content changed')
    perf = load('mac_stage_performance',BASE/'mac-14b-qualification-2026-11-28/summarize_performance.py')
    sleep = load('mac_stage_sleep',BASE/'mac-native-bundles-2026-11-28/check_sleep.py')
    result = dict(run=run.name, evidence_manifest_sha256=sha(manifest_path), verified_files=len(manifest),
                  generated_at_utc=datetime.now(timezone.utc).isoformat(), performance=perf.summarize(run))
    samples = run/'server/memory-samples.jsonl'
    if not samples.exists():
        result['sleep'] = {'evaluated':False, 'reason':'no server measurement interval'}
        return result
    stamps = [m.group(1) for line in power_log.splitlines() if (m := re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})\s',line))]
    values = [json.loads(line) for line in samples.read_bytes().splitlines()]
    start, end = [datetime.fromisoformat(row['timestamp']) for row in (values[0], values[-1])]
    first = datetime.strptime(min(stamps), '%Y-%m-%d %H:%M:%S %z') if stamps else None
    result['power_log_coverage'] = dict(oldest_timestamp=min(stamps,default=None),last_timestamp=max(stamps,default=None),
                                        acquisition_start=start.isoformat(),acquisition_end=end.isoformat())
    if first is None or first > start:
        result['sleep'] = {'evaluated':False, 'reason':'power log does not cover acquisition start'}
        return result
    # Preserve only dated sleep transitions overlapping the interval (plus nearest
    # preceding/following transition) so intervals can be independently inspected.
    transitions = []
    for line in power_log.splitlines():
        m = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})\s+(?:Sleep|Wake|DarkWake)\s', line)
        if m:
            transitions.append((datetime.strptime(m[1], '%Y-%m-%d %H:%M:%S %z'), line))
    prior = [line for stamp,line in transitions if stamp < start]
    after = [line for stamp,line in transitions if stamp > end]
    within = [line for stamp,line in transitions if start <= stamp <= end]
    result['power_transitions'] = dict(last_before=prior[-1:] or [], during=within, first_after=after[:1] or [])
    result['sleep'] = dict(evaluated=True, **sleep.check(run, power_log))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    power_log = subprocess.check_output(['/usr/bin/pmset', '-g', 'log'], text=True, timeout=120)
    print(json.dumps(summarize(args.run, power_log), indent=2, allow_nan=False))
