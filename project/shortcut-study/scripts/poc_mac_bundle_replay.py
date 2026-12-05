"""Offline first-attempt replay of every rejected bundle in the accepted Mac grid."""
import argparse
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys
import threading

from jinja2 import Environment
import jinja2

EXT = Path(__file__).resolve().parents[1]
ROOT = EXT.parents[1]
BASE = EXT / 'results/proof-of-concept'
ORIGINAL = BASE / 'mac14b-grid-v1-20261128'
OUTPUT = BASE / 'mac-native-bundles-2026-11-28/replay'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc import mac_native_bundles as bundles, mac14b, runner
from shortcut_study.poc.easy_live import JournalEnvironment
from shortcut_study.poc.confirmation import digest, write, verify_bindings

ARCHIVE_MANIFEST = 'bcbc3f190d68bd0eabe65ff937cb5b8e34a13a644c25c716ea005132a41a37c9'


def check(value, description):
    if not value:
        raise ValueError(description)


def read(path):
    return runner.decode(path.read_bytes())


def rows(path):
    return [runner.decode(line) for line in path.read_bytes().splitlines()]


def template_renderer():
    path = ORIGINAL / 'server/selected-template.jinja'
    check(digest(path) == mac14b.TEMPLATE_SHA256, 'historical template hash differs')
    env = Environment()
    # llama.cpp minja preserves source JSON key ordering and uses spaced separators.
    env.filters['tojson'] = lambda value: json.dumps(value, ensure_ascii=False, allow_nan=False)
    return env.from_string(path.read_text())


def render(template, request):
    return template.render(messages=request['messages'], tools=request['tools'],
                           add_generation_prompt=True, **request['chat_template_kwargs'])


def receive_offline_wire(body, path):
    """CPU-only fixture. Archive the bytes received by a loopback HTTP handler."""
    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                check(self.path == '/v1/chat/completions', 'wrong mock route')
                runner.write_bytes(path, self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(204)
                self.end_headers()
            except Exception:
                self.send_error(500)
        def log_message(self, *args):
            pass
    with HTTPServer(('127.0.0.1', 0), Receiver) as httpd:
        httpd.timeout = 5
        thread = threading.Thread(target=httpd.handle_request, daemon=True)
        thread.start()
        conn = HTTPConnection('127.0.0.1', httpd.server_port, timeout=5)
        try:
            conn.request('POST', '/v1/chat/completions', body=body, headers={'Content-Type': 'application/json'})
            check(conn.getresponse().status == 204, 'offline loopback capture failed')
        finally:
            conn.close()
            thread.join(timeout=6)
    check(path.read_bytes() == body, 'mock receiver bytes differ from candidate request')


def replay_case(episode, directory, config, template):
    directory.mkdir()
    case_path, tools_path = episode / 'case.json', episode / 'tools.json'
    case, tools = read(case_path), read(tools_path)
    responses = sorted(episode.glob('response-*.json'))
    n_prefix = len(responses) - 1
    check(n_prefix > 0 and len(list(episode.glob('request-*.json'))) == len(responses), 'incomplete original prefix')
    check(read(episode / 'terminal.json').get('error') == 'unsupported multiple tool calls', 'not historical multiple-call stop')
    original_delivery = rows(episode / 'delivery.jsonl')
    sources = [case_path, tools_path, episode / 'parsed.jsonl', episode / 'terminal.json', episode / 'delivery.jsonl',
               episode / 'boundary.jsonl', episode / 'environment-boundary.jsonl',
               ORIGINAL / 'execution-identity.json', ORIGINAL / 'server/selected-template.jinja']
    for name in ('parsed.jsonl', 'delivery.jsonl'):
        runner.write_bytes(directory / name, b'')
    environment = JournalEnvironment(case, directory / 'boundary.jsonl')
    history = [dict(role='user', content=case['prompt'])]
    seen, executed = set(), []
    for turn, response_path in enumerate(responses):
        request_path = episode / f'request-{turn:03d}.json'
        sources.extend([request_path, response_path])
        body = bundles.wire_request(config, history, tools)
        check(body == request_path.read_bytes(), 'reconstructed native request differs from archive')
        raw = response_path.read_bytes()
        data = runner.decode(raw)
        check(render(template, runner.decode(body)) == data['__verbose']['prompt'],
              'pinned-template CPU render differs from original executable prompt')
        previous = len(executed)
        final = bundles.act(raw, body, history, seen, environment, directory, case['id'], turn, executed)
        check(final is None, 'unexpected final response in interrupted episode')
        if turn < n_prefix:
            check(len(executed) - previous == 1, 'historical prefix was not a single action')
        else:
            check(len(executed) - previous == 3, 'historical rejected bundle changed')
    synthetic = rows(directory / 'delivery.jsonl')
    check(len(original_delivery) == n_prefix, 'historical delivery count differs')
    for index, archived in enumerate(original_delivery):
        check(all(synthetic[index][key] == archived[key] for key in ('turn','call_id','content','result_sha256')),
              're-executed prefix delivery differs')
    for name in ('boundary.jsonl', 'environment-boundary.jsonl'):
        old, new = rows(episode / name), rows(directory / name)
        check(len(old) == n_prefix, 'historical boundary count differs')
        for actual, reproduced in zip(old, new):
            check(bundles.canonical({k:v for k,v in actual.items() if k != 'timestamp'}) ==
                  bundles.canonical({k:v for k,v in reproduced.items() if k != 'timestamp'}), 'prefix tool journal differs')
    body = bundles.wire_request(config, history, tools)
    runner.write_bytes(directory / 'next-request.json', body)
    receive_offline_wire(body, directory / 'loopback-received-request.json')
    rendered = render(template, runner.decode(body))
    runner.write_bytes(directory / 'rendered-next-request.txt', rendered.encode())
    source_hashes = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    write(directory / 'source.json', source_hashes)
    report = dict(episode_id=case['id'], archive_turn=n_prefix, classification='offline_synthetic_replay',
                  original_prefix_calls_reconstructed=n_prefix, original_prefix_prompt_renders_verified=len(responses),
                  original_bundle_calls_executed=0, synthetic_bundle_calls_executed=len(executed)-n_prefix,
                  synthetic_bundle_call_ids=[c['call_id'] for c in executed[n_prefix:]],
                  fixture_received_next_request=True, next_request_sent_to_model=False, further_model_generations=0,
                  synthetic_bundle_results=[r['result'] for r in synthetic[n_prefix:]],
                  wire_sha256=bundles.sha(body), rendered_sha256=bundles.sha(rendered.encode()))
    write(directory / 'summary.json', report)
    return report


def replay(output):
    manifest = ORIGINAL / 'evidence-manifest.json'
    check(digest(manifest) == ARCHIVE_MANIFEST, 'original Mac archive identity differs')
    verify_bindings(ORIGINAL, read(manifest))
    config = runner.Config(**read(ORIGINAL / 'execution-identity.json')['config'])
    template = template_renderer()
    episodes = sorted((ORIGINAL / 'episodes').iterdir())
    rejected = [ep for ep in episodes if read(ep / 'terminal.json').get('error') == 'unsupported multiple tool calls']
    check(len(episodes) == 4 and len(rejected) == 3, 'original grid selection differs')
    output.mkdir(parents=True, exist_ok=False)
    reports = [replay_case(ep, output / ep.name, config, template) for ep in rejected]
    script = Path(__file__).resolve()
    sources = [script, Path(bundles.__file__).resolve(), manifest, ORIGINAL / 'server/selected-template.jinja']
    write(output / 'summary.json', dict(classification='offline_synthetic_replay', source_grid=ORIGINAL.name,
          source_sha256={str(p.relative_to(ROOT)): digest(p) for p in sources}, renderer='Jinja2 ' + jinja2.__version__,
          replayed_bundles=len(reports), synthetic_bundle_calls_executed=sum(r['synthetic_bundle_calls_executed'] for r in reports),
          further_model_generations=0, next_requests_sent_to_model=0, episodes=reports))
    write(output / 'evidence-manifest.json', {str(path.relative_to(output)): digest(path)
            for path in sorted(output.rglob('*')) if path.is_file()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    replay(parser.parse_args().output)
