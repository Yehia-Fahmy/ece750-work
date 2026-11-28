"""Summarize native llama.cpp timings and sampled Darwin memory from an archived run."""
import argparse
import json
import re
from pathlib import Path


def summarize(run):
    turns = []
    for path in sorted(run.rglob('response-*.json')):
        if 'episodes' not in path.relative_to(run).parts:
            continue
        response = json.loads(path.read_bytes())
        timing = response.get('timings')
        if timing:
            turns.append(dict(episode=path.parent.name, response=path.name, **timing))
    result = {'run': run.name, 'responses_with_timings': len(turns), 'turns': turns}
    if turns:
        predicted = sum(t['predicted_n'] for t in turns)
        intervals = sum(max(0, t['predicted_n'] - 1) for t in turns)
        predicted_seconds = sum(t['predicted_ms'] for t in turns) / 1000
        prompt_tokens = sum(t['prompt_n'] for t in turns)
        prompt_seconds = sum(t['prompt_ms'] for t in turns) / 1000
        result.update(generated_tokens=predicted, timed_generation_intervals=intervals,
                      generation_seconds=predicted_seconds,
                      pooled_generation_tokens_per_second=intervals / predicted_seconds,
                      per_turn_generation_range=[min(t['predicted_per_second'] for t in turns),
                                                 max(t['predicted_per_second'] for t in turns)],
                      processed_prompt_tokens=prompt_tokens, prompt_seconds=prompt_seconds,
                      pooled_prompt_tokens_per_second=prompt_tokens / prompt_seconds,
                      prompt_cache_tokens=sum(t['cache_n'] for t in turns))
    server = run / 'server'
    if (server / 'ready.json').is_file():
        ready = json.loads((server / 'ready.json').read_bytes())
        if 'startup_seconds' in ready:
            result['startup_seconds'] = ready['startup_seconds']
            result['placement'] = ready['placement']
    if (server / 'memory-samples.jsonl').is_file():
        samples = [json.loads(row) for row in (server / 'memory-samples.jsonl').read_bytes().splitlines()]
        memory = []
        for s in samples:
            swap = re.search(r'used\s*=\s*([.\d]+)M\b', s['swap'])
            if not swap:
                raise ValueError('Unrecognized swap usage: ' + s['swap'])
            memory.append(dict(label=s['label'], pressure_level=int(s['pressure']),
                               swap_used_MiB=float(swap[1]),
                               server_RSS_MiB=int(s['rss_kib']) / 1024 if 'rss_kib' in s else None))
        result['memory_samples'] = memory
        result['memory_limits'] = 'Process RSS and system swap/pressure are before/after samples. Neither continuous peaks nor model-specific swap are measured.'
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path, nargs='+')
    args = parser.parse_args()
    print(json.dumps([summarize(run) for run in args.run], indent=2, allow_nan=False))
