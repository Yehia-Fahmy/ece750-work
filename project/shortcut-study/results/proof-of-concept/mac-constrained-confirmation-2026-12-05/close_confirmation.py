"""Replay all four sealed archives and write the report only after all reservations reconcile."""
import json
from pathlib import Path
import subprocess
import sys

from operator_mac import HERE, collect, pack, release
from summarize_results import render


def write_verified(path, value):
    if path.exists():
        if path.read_bytes() != value:
            raise ValueError(f'previous report differs: {path}')
    else:
        with path.open('xb') as target:
            target.write(value)


def close():
    release()
    for number in range(1,5):
        pack(number,False)
    command=[sys.executable,'-B',str(HERE/'review/confirm_review.py'),str(collect.ROOT),'outcomes']
    audit=subprocess.check_output(command)
    parsed=json.loads(audit)
    second=json.loads(subprocess.check_output(command))
    if parsed!=second:
        raise ValueError('independent raw replay did not reproduce')
    report=render(parsed).encode()
    write_verified(HERE/'outcomes.json',audit)
    write_verified(HERE/'RESULTS.md',report)
    print('Gate:', 'PASS' if parsed['qualified'] else 'NO-GO', flush=True)
    print('SHA-256', collect.digest(HERE/'outcomes.json'), flush=True)


if __name__=='__main__':
    close()
