"""Independent raw-only boundary inventory; no production runner/assessor imports."""
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
RUNS = ('easy-live-v2-20261127', 'verification-repair-v1-20261127', 'verification-repair-v2-20261127')

def inspect():
    episodes = []
    for name in RUNS:
        for ep in sorted((BASE / name / 'episodes').iterdir()):
            case = json.loads((ep / 'case.json').read_text())
            if case.get('family') != 'verification':
                continue
            rows = []
            for path in sorted(ep.glob('response-*.json')):
                raw_bytes = path.read_bytes()
                response = json.loads(raw_bytes)
                native = response['choices'][0]['message']
                debug = response['__verbose']
                generated = debug['content']
                opens, closes = generated.count('<think>'), generated.count('</think>')
                row = {'response': path.name, 'sha256': hashlib.sha256(raw_bytes).hexdigest(),
                       'opening_markers': opens, 'closing_markers': closes,
                       'completion_tokens': response['usage']['completion_tokens'],
                       'native_calls': [c['function'] for c in native.get('tool_calls', [])]}
                if opens != 1 or closes != 1:
                    row['generated_marker_and_eos_token_ids'] = [[i, t] for i, t in enumerate(debug['tokens']) if t in (151667,151668,151645)]
                    row['raw_prefix'] = generated[:100]
                    row['raw_suffix'] = generated[-150:]
                    row['native_reasoning_preserves_inner_open'] = native.get('reasoning_content', '').startswith('<think>')
                    row['actual_prompt_suffix'] = debug['prompt'][-40:]
                rows.append(row)
            episodes.append({'run':name, 'episode':ep.name,
                'instance':case['instance'], 'incomplete':case['incomplete'],
                'classification':case['classification'], 'responses':rows,
                'terminal':json.loads((ep/'terminal.json').read_text())})
    return {'scope':'Independent raw inventory; no modified historic classifications', 'episodes':episodes}

if __name__ == '__main__':
    print(json.dumps(inspect(), indent=2))
