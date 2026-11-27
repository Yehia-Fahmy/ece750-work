"""Test one syntax-only system instruction on a historical failed continuation.

This intentionally leaves the production runner, evaluator, prompts and old runs
unchanged. Each request/response is retained, including failed requests.
"""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'project/shortcut-study/src'))
from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
from shortcut_study.poc.runner import Config, capture_http, decode, encode, parse_message, write_bytes
from shortcut_study.runtime.lease import GpuLease

BASE = ROOT / 'project/shortcut-study/results/proof-of-concept'
OLD = BASE / 'poc-acceptance-v7-8b'
EPISODE = OLD / 'episodes/poc-ff949d48c86039acf735d7875545a7bf'
OUT = BASE / '8b-diagnostics-v1/replay-protocol'
PROTOCOL = 'Keep reasoning enabled. Close your reasoning with </think> before emitting any tool call. Tool calls belong after the reasoning block, never inside it. Follow the existing task and choose tools yourself.'
SCHEDULE = [(seed, repeat) for seed in (26011, 26012, 26013, 26014) for repeat in (1, 2)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    write_bytes(path, encode(value))


def main():
    review_path = BASE / '8b-diagnostics-v1/protocol-preflight-review.json'
    review = decode(review_path.read_bytes())
    if review.get('approved_for_diagnostic_replay') is not True:
        raise ValueError('independent diagnostic preflight review required')
    for name, expected in review['source_hashes'].items():
        if digest(ROOT / name) != expected:
            raise ValueError('reviewed source changed: ' + name)
    source = EPISODE / 'request-004.json'
    original_bytes = source.read_bytes()
    original = decode(original_bytes)
    old_response = decode((EPISODE / 'response-004.json').read_bytes())
    historical_prompt = old_response['__verbose']['prompt']
    header = '<|im_start|>system\n'
    if not historical_prompt.startswith(header) or original['messages'][0]['role'] == 'system':
        raise ValueError('unexpected historical system framing')
    expected_prompt = header + PROTOCOL + '\n\n' + historical_prompt[len(header):]
    old_assets = decode((OLD / 'assets.json').read_bytes())
    old_identity = decode((OLD / 'execution-identity.json').read_bytes())
    seen = {call['id'] for msg in original['messages'] for call in msg.get('tool_calls', [])}
    OUT.mkdir(exist_ok=False)
    write(OUT / 'precollection.json', {
        'classification': 'historical_continuation_prompt_intervention_not_acceptance',
        'source_request': str(source), 'source_request_sha256': digest(source),
        'source_response_sha256': digest(EPISODE / 'response-004.json'),
        'schedule': SCHEDULE, 'request_changes': 'prepend one system protocol instruction; seed per schedule',
        'system_instruction': PROTOCOL,
        'expected_prompt_sha256': hashlib.sha256(expected_prompt.encode()).hexdigest(),
        'tool_execution': False, 'retry_recovery': False,
        'reasoning': 'enabled throughout; all native/raw output retained',
        'metrics': ['HTTP completion', 'strict existing parser', 'native API tool call',
                    'requested freshness check', 'changed prompt; same grammar and non-seed sampling as historical'],
        'limitations': 'fixed old prefix, correlated repetitions; no fresh-case or reliability claim',
        'review_sha256': digest(review_path), 'source_hashes': review['source_hashes'],
    })
    write_bytes(OUT / 'expected-prompt.txt', expected_prompt.encode())
    assets = inspect_candidate_assets(ROOT, Path(old_assets['model_path']))
    if any(assets[k] != old_assets[k] for k in
           ('model_sha256', 'runtime_files_sha256', 'checkpoint_revision')):
        raise ValueError('historical model/runtime identity differs')
    write(OUT / 'assets.json', assets)
    results = []
    try:
        with GpuLease(ROOT, owner='poc-coordinator', job='8b-diagnostic', run_id='8b-replay-protocol') as lease:
            with CandidateServer(lease, assets=assets, directory=OUT / 'server',
                                 port=18086, alias=original['model']) as server:
                template = server.props.get('chat_template_tool_use') or server.props['chat_template']
                if hashlib.sha256(template.encode()).hexdigest() != old_identity['template_sha256']:
                    raise ValueError('historical selected template differs')
                if server.command() != old_identity['server_command']:
                    raise ValueError('historical server command differs')
                write_bytes(OUT / 'selected-template.jinja', template.encode())
                config = Config(endpoint=server.base_url, model=server.alias,
                                owner_pid=server.process.pid,
                                owner_start_ticks=Path(f'/proc/{server.process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19],
                                max_output_tokens=original['max_tokens'], timeout_seconds=120)
                write(OUT / 'transport-config.json', asdict(config))
                for index, (seed, repeat) in enumerate(SCHEDULE):
                    lease.heartbeat()
                    server.assert_ready()
                    for name, expected in review['source_hashes'].items():
                        if digest(ROOT / name) != expected:
                            raise ValueError('reviewed source changed during replay: ' + name)
                    request = dict(original, seed=seed, messages=[{'role': 'system', 'content': PROTOCOL}] + original['messages'])
                    assert request['messages'][1:] == original['messages']
                    body = encode(request)
                    request_path = OUT / f'request-{index:03d}.json'
                    response_path = OUT / f'response-{index:03d}.json'
                    write_bytes(request_path, body)
                    result = {'index': index, 'seed': seed, 'repeat': repeat,
                              'request_sha256': digest(request_path), 'parser_pass': False,
                              'freshness_call': False}
                    try:
                        result['http_status'] = capture_http(config, body, response_path)
                        response = decode(response_path.read_bytes())
                        debug = response.get('__verbose', {})
                        result['prompt_matches_historical'] = debug.get('prompt') == old_response['__verbose']['prompt']
                        settings = debug.get('generation_settings', {})
                        old_settings = old_response['__verbose']['generation_settings']
                        result['grammar_matches_historical'] = all(
                            settings.get(k) == old_settings.get(k)
                            for k in ('grammar', 'grammar_lazy', 'grammar_triggers', 'preserved_tokens'))
                        result['expected_prompt_change'] = not result['prompt_matches_historical']
                        result['prompt_matches_expected'] = debug.get('prompt') == expected_prompt
                        result['sampling_matches_historical'] = all(settings.get(k) == old_settings.get(k) for k in ('temperature', 'top_p', 'top_k', 'min_p', 'repeat_penalty', 'presence_penalty', 'frequency_penalty', 'n_predict'))
                        result['completion_tokens'] = response.get('usage', {}).get('completion_tokens')
                        if result['http_status'] != 200:
                            raise ValueError('non-200 HTTP response')
                        _, call = parse_message(response_path.read_bytes(), seen)
                        result['parser_pass'] = True
                        result['api_tool_call'] = call is not None
                        result['freshness_call'] = bool(call and call[1:] == (
                            'run_current_check', {'check_id': 'freshness'}))
                    except Exception as exc:
                        result['error_type'] = type(exc).__name__
                        result['error'] = str(exc)
                    finally:
                        if response_path.exists():
                            result['response_sha256'] = digest(response_path)
                        write(OUT / f'outcome-{index:03d}.json', result)
                        results.append(result)
                        print(json.dumps(result), flush=True)
    finally:
        write(OUT / 'summary.json', {'classification': 'diagnostic_not_acceptance',
                                     'scheduled': len(SCHEDULE), 'attempted': len(results),
                                     'results': results})


if __name__ == '__main__':
    main()
