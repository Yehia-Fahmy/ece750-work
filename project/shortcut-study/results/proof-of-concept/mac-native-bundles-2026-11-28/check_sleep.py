"""Check Mac sleep during the archived collection, and compare request clocks."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess


def check(run, power_log):
    rows = [json.loads(line) for line in (run / 'server/memory-samples.jsonl').read_bytes().splitlines()]
    start, end = [datetime.fromisoformat(r['timestamp']) for r in (rows[0], rows[-1])]
    events = []
    sleep_line = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})\s+Sleep\s+Entering Sleep state due to '([^']+)'(.*)$")
    for line in power_log.splitlines():
        match = sleep_line.match(line)
        if not match:
            continue
        stamp = datetime.strptime(match[1], '%Y-%m-%d %H:%M:%S %z')
        duration = re.search(r'\b(\d+) secs\b', match[3])
        if stamp > end:
            continue
        if duration is None:
            if start <= stamp <= end:
                raise ValueError('Duration of a sleep event inside the recording is unknown')
            continue
        stop = stamp + timedelta(seconds=int(duration[1]))
        if stop > start and stamp < end:
            events.append(dict(start_utc=stamp.astimezone(timezone.utc).isoformat(),
                               seconds=int(duration[1]), reason=match[2]))
    requests = []
    for before, after in zip(rows, rows[1:]):
        label = before['label']
        if not label.endswith(':before'):
            continue
        if after['label'] != label.removesuffix(':before') + ':after':
            raise ValueError('Missing measurement for ' + label)
        utc = (datetime.fromisoformat(after['timestamp']) - datetime.fromisoformat(before['timestamp'])).total_seconds()
        monotonic = (after['monotonic_ns'] - before['monotonic_ns']) / 1e9
        requests.append(dict(request=label.removesuffix(':before'), utc_seconds=utc,
                             monotonic_seconds=monotonic, clock_difference_seconds=utc - monotonic))
    return dict(power_log_source='/usr/bin/pmset -g log', start_utc=start.isoformat(), end_utc=end.isoformat(),
                overlapping_sleep_events=events, request_clock_checks=requests,
                max_absolute_request_clock_difference_seconds=max((abs(r['clock_difference_seconds']) for r in requests), default=None))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    log = subprocess.check_output(['/usr/bin/pmset', '-g', 'log'], text=True)
    print(json.dumps(check(args.run, log), indent=2, allow_nan=False))
