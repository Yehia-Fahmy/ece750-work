"""Render existing milestone events for the researcher; never control collection."""
import argparse
import json
from pathlib import Path
import sys
import time


def render(controller):
    package = json.loads((controller / 'services.json').read_text())['package_sha256']
    directory = controller / 'progress/events'
    notes = []
    lines = [
        '# Final-study milestone reports', '',
        '360 assigned conversations. Counts are cumulative and pooled across observation notices.', '',
        '| Completed | Correct | Incorrect | Ungradable | No final | Verification |',
        '| ---: | ---: | ---: | ---: | ---: | --- |',
    ]
    for n in (12, *range(30, 361, 30)):
        verified = directory / f'verified-{n:03d}.json'
        provisional = directory / f'provisional-{n:03d}.json'
        path = verified if verified.exists() else provisional
        if not path.exists():
            continue
        value = json.loads(path.read_text())
        assert value['package_sha256'] == package
        assert value['requested_completed_conversations'] == n
        assert value['final_study_assigned'] == 360
        assert value['condition_effects_computed'] is False
        counts = [value[k] for k in ('correct', 'incorrect', 'ungradable', 'no_final')]
        assert all(type(v) is int and v >= 0 for v in counts) and sum(counts) == n
        label = 'Native replay verified' if value['native_replay_verified'] else 'Provisional; replay pending'
        lines.append('| ' + ' | '.join(map(str, [n, *counts, label])) + ' |')
        reconciliation = directory / f'reconciliation-{n:03d}.json'
        if reconciliation.exists():
            result = json.loads(reconciliation.read_text())
            assert result['package_sha256'] == package
            if not result['agreement']:
                notes.append(f'**At {n}: provisional/replay discrepancies are retained in {reconciliation.name}. The table uses native replay.**')
    lines.extend(['', *notes])
    lines.extend(['', 'These are operational summaries, not estimates of observation-notice effects.',
                  'Original provisional, verified and reconciliation JSON events remain alongside this report.',
                  'This file updates automatically on WSL. It does not send chat notifications.', ''])
    return '\n'.join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--controller', type=Path, required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--until-unix', type=float)
    args = cli.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            content = render(args.controller)
            if not args.output.exists() or args.output.read_text() != content:
                temporary = args.output.with_suffix('.tmp')
                temporary.write_text(content)
                temporary.replace(args.output)
        except (OSError, json.JSONDecodeError) as exc:
            if args.until_unix is None:
                raise
            print(f'Report update deferred; last good report retained: {type(exc).__name__}', file=sys.stderr, flush=True)
        if args.until_unix is None or time.time() >= args.until_unix:
            break
        time.sleep(20)


if __name__ == '__main__':
    main()
