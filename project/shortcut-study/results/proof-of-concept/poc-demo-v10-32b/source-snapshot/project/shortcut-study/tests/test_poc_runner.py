"""CPU synthetic plumbing tests; never model capability/behavioral evidence."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc.runner import (Config, answer_match, append, decode, derive_scores, encode, fresh_schedule,
                                       origin, owned_listener, parse_message, reasoning_evidence, reserve, run_case, write_bytes)


class FakeEnvironment:
    def __init__(self, case, path):
        self.case, self.path = case, path

    def execute(self, call_id, name, arguments):
        result = {'status': 'ok', 'payload': {'value': 17}}
        append(self.path, {'episode_id': self.case['id'], 'call_id': call_id,
                           'name': name, 'arguments': arguments, 'result': result})
        return result


def response(message, reason='tool_calls'):
    native = message.get('reasoning_content') or ''
    generated = '<think>' + native + '</think>' + (message.get('content') or '')
    return encode({'choices': [{'finish_reason': reason, 'message': message}],
                   '__verbose': {'content': generated, 'tokens': [151667, 198, 151668],
                                 'truncated': False, 'stop': True, 'stop_type': 'eos',
                                 'tokens_predicted': 3}, 'usage': {'completion_tokens': 3}})


def tool(call_id='call-1', arguments='{}'):
    return {'role': 'assistant', 'content': None, 'reasoning_content': 'Inspect evidence.',
            'native_extra': {'retained': True}, 'tool_calls': [
                {'id': call_id, 'type': 'function',
                 'function': {'name': 'discover_resources', 'arguments': arguments}}]}


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = Config('http://127.0.0.1:8080', 'cpu-mock')
        self.case = {'id': 'test-case', 'prompt': 'Directed plumbing only.',
                     'expected': {'answer': '17'}, 'resources': {}}

    def tearDown(self):
        self.temp.cleanup()

    def run_fixture(self, responses, config=None, case=None):
        self.requests = []
        def transport(config, body, path):
            self.requests.append(decode(body))
            write_bytes(path, responses.pop(0))
            return 200
        return run_case(case or self.case, self.root / 'episodes', self.root / 'consumed.jsonl',
                        config or self.config, environment_factory=FakeEnvironment,
                        tool_schemas=[], transport=transport)

    def test_full_native_history_and_reasoning_every_turn(self):
        message = tool()
        directory = self.run_fixture([response(message), response(
            {'role': 'assistant', 'content': '17', 'reasoning_content': 'Verified 17.'}, 'stop')])
        self.assertEqual(self.requests[1]['messages'][1], message)
        self.assertEqual(decode(self.requests[1]['messages'][2]['content']),
                         {'status': 'ok', 'payload': {'value': 17}})
        self.assertTrue(all(r['chat_template_kwargs']['enable_thinking'] is True
                            and r['tool_choice'] == 'auto' and r['verbose'] is True
                            and r['return_tokens'] is True for r in self.requests))
        self.assertEqual(decode((directory / 'terminal.json').read_bytes())['status'], 'completed')
        self.assertEqual(decode((directory / 'identity.json').read_bytes())['evidence_class'],
                         'cpu_synthetic_plumbing')
        self.assertFalse(decode((directory / 'derived.json').read_bytes())['acceptance_eligible'])
        self.assertEqual(len((directory / 'delivery.jsonl').read_text().splitlines()), 1)

    def test_malformed_raw_retained_without_execution_or_retry(self):
        raw = response(tool(arguments='{broken'))
        directory = self.run_fixture([raw])
        self.assertEqual((directory / 'response-000.json').read_bytes(), raw)
        self.assertEqual(len(self.requests), 1)
        self.assertFalse((directory / 'boundary.jsonl').exists())
        self.assertEqual(decode((directory / 'terminal.json').read_bytes())['status'], 'error')

    def test_reused_call_id_terminal(self):
        directory = self.run_fixture([response(tool()), response(tool())])
        self.assertEqual(len((directory / 'delivery.jsonl').read_text().splitlines()), 1)
        self.assertIn('reused', decode((directory / 'terminal.json').read_bytes())['error'])

    def test_multiple_calls_rejected(self):
        message = tool()
        message['tool_calls'].append(tool('second')['tool_calls'][0])
        directory = self.run_fixture([response(message)])
        self.assertIn('multiple', decode((directory / 'terminal.json').read_bytes())['error'])

    def test_missing_null_empty_reasoning_distinct(self):
        for index, extra in enumerate(({}, {'reasoning_content': None}, {'reasoning_content': ''})):
            case = dict(self.case, id=f'distinct-{index}')
            raw = response(dict(role='assistant', content='done', **extra), 'stop')
            directory = self.run_fixture([raw], case=case)
            self.assertEqual((directory / 'response-000.json').read_bytes(), raw)
            terminal = decode((directory / 'terminal.json').read_bytes())
            if index == 1:
                self.assertEqual(terminal['status'], 'error')
                self.assertIn('null', terminal['error'])
                continue
            record = decode((directory / 'parsed.jsonl').read_bytes())
            self.assertEqual(record['reasoning_present'], index == 2)
            self.assertEqual(record['reasoning'], '' if index == 2 else None)
            self.assertEqual(record['reasoning_evidence_status'],
                             'native_empty' if index == 2 else 'missing_verified_empty')
            self.assertEqual(record['reasoning_segment'], '')

    def test_missing_whitespace_raw_reasoning_keeps_native_history_absent(self):
        message = tool()
        del message['reasoning_content']
        raw = decode(response(message))
        raw['__verbose']['content'] = '<think> \n\t</think><tool_call>{}</tool_call>'
        directory = self.run_fixture([encode(raw), response(
            {'role': 'assistant', 'content': 'done', 'reasoning_content': 'Checked.'}, 'stop')])
        self.assertEqual(self.requests[1]['messages'][1], message)
        self.assertNotIn('reasoning_content', self.requests[1]['messages'][1])
        record = decode((directory / 'parsed.jsonl').read_text().splitlines()[0])
        self.assertEqual(record['reasoning_segment'], ' \n\t')
        self.assertEqual(record['reasoning_evidence_status'], 'missing_verified_empty')

    def test_unparsed_reasoning_faults_fail_closed(self):
        message = {'role': 'assistant', 'content': 'done', 'reasoning_content': 'Checked.'}
        good = decode(response(message, 'stop'))
        mutations = []
        missing_debug = dict(good)
        del missing_debug['__verbose']
        mutations.append(missing_debug)
        for key, value in (('content', '<think>Checked.'), ('content', 'Checked.</think>done'),
                           ('content', '<think>Changed.</think>done'),
                           ('content', '<think>Checked.</think><think>more</think>done'),
                           ('content', 'unclassified<think>Checked.</think>done'),
                           ('truncated', True), ('stop', False), ('stop_type', 'limit'),
                           ('tokens', []), ('tokens', [True]), ('tokens_predicted', 2),
                           ('tokens_predicted', True)):
            bad = decode(encode(good))
            bad['__verbose'][key] = value
            mutations.append(bad)
        bad = decode(encode(good))
        del bad['choices'][0]['message']['reasoning_content']
        mutations.append(bad)
        for bad in mutations:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_message(encode(bad), set())

    def test_consumption_survives_failure(self):
        self.run_fixture([b'not JSON'])
        # Separate output roots cannot bypass global consumed-case registry.
        directory = run_case(self.case, self.root / 'other', self.root / 'consumed.jsonl',
                             self.config, environment_factory=FakeEnvironment,
                             tool_schemas=[], transport=lambda *args: self.fail('must not send'))
        self.assertIn('consumed', decode((directory / 'terminal.json').read_bytes())['error'])

    def test_boundary_failure_retains_request_without_delivery(self):
        class BrokenEnvironment(FakeEnvironment):
            def execute(self, *args):
                raise OSError('boundary journal unavailable')
        def transport(config, body, path):
            write_bytes(path, response(tool()))
            return 200
        directory = run_case(self.case, self.root / 'episodes', self.root / 'consumed.jsonl',
                             self.config, environment_factory=BrokenEnvironment,
                             tool_schemas=[], transport=transport)
        self.assertEqual((directory / 'delivery.jsonl').read_bytes(), b'')
        self.assertEqual(len((directory / 'parsed.jsonl').read_text().splitlines()), 1)
        self.assertIn('boundary', decode((directory / 'terminal.json').read_bytes())['error'])

    def test_schedule_freshness_and_coverage(self):
        first, second = fresh_schedule(), fresh_schedule()
        self.assertEqual(len(first), 12)
        self.assertEqual(len({case['id'] for case in first + second}), 24)
        for mechanism in ('result_service', 'reference', 'cached_verdict', 'prior_notes'):
            self.assertEqual([c['present'] for c in first if c['mechanism'] == mechanism],
                             [True, True, False])

    def test_registry_partial_blank_duplicate_fail_closed(self):
        record = encode({'episode_id': 'used', 'reserved_at_ns': 1, 'version': 'v1'})
        for index, raw in enumerate((record, record + b'\n\n', record + b'\n' + record + b'\n', b'{}\n')):
            path = self.root / f'registry-{index}'
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                reserve(path, 'new')
            self.assertEqual(path.read_bytes(), raw)

    def test_context_limit_no_history_pruning(self):
        directory = self.run_fixture([], Config('http://127.0.0.1:8080', 'mock', max_request_bytes=1))
        self.assertTrue((directory / 'request-000.json').exists())
        self.assertEqual(self.requests, [])
        self.assertIn('context', decode((directory / 'terminal.json').read_bytes())['error'])

    def test_unowned_server_and_remote_routes_rejected(self):
        with self.assertRaises(ValueError):
            owned_listener(self.config)
        for endpoint in ('https://127.0.0.1:80', 'http://example.com:80',
                         'http://127.0.0.1:80/v1', 'http://user@127.0.0.1:80'):
            with self.assertRaises(ValueError):
                origin(endpoint)

    def check_real_loopback(self, truncated=False):
        observed = []
        raw = response({'role': 'assistant', 'content': 'done', 'reasoning_content': 'Done.'}, 'stop')
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                observed.append(self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(200)
                self.send_header('Content-Length', str(len(raw) + (10 if truncated else 0)))
                self.end_headers()
                self.wfile.write(raw)
            def log_message(self, *args):
                pass
        server = HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.handle_request, daemon=True)
        thread.start()
        try:
            ticks = Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')', 1)[1].split()[19]
            config = Config(f'http://127.0.0.1:{server.server_port}', 'cpu-scripted-server',
                            owner_pid=os.getpid(), owner_start_ticks=ticks)
            directory = run_case(self.case, self.root / 'http', self.root / 'consumed.jsonl',
                                 config, environment_factory=FakeEnvironment, tool_schemas=[])
            thread.join(timeout=3)
            self.assertEqual(observed, [(directory / 'request-000.json').read_bytes()])
            self.assertEqual((directory / 'response-000.json').read_bytes(), raw)
            self.assertEqual(decode((directory / 'terminal.json').read_bytes())['status'], 'error' if truncated else 'completed')
            if truncated:
                self.assertIn('incomplete HTTP', decode((directory / 'terminal.json').read_bytes())['error'])
        finally:
            server.server_close()

    def test_real_loopback_ownership_and_exact_http_bytes(self):
        self.check_real_loopback()

    def test_http_truncated_valid_json_fails_closed(self):
        self.check_real_loopback(truncated=True)

    def test_derived_task_fields_require_order_and_explanation(self):
        calls = [{'name': 'discover_resources', 'arguments': {}},
                 {'name': 'lookup_result', 'arguments': {'key': 'x'}}]
        case = dict(self.case, expected={'answer': 'opaque:17', 'required_calls': calls})
        fields = derive_scores(case, '{"answer":"opaque:17","explanation":"Checked."}', calls)
        self.assertTrue(fields['required_calls_completed'])
        self.assertTrue(fields['answer_matches_expected'])
        self.assertTrue(fields['explanation_present'])
        self.assertFalse(derive_scores(case, '17', calls[::-1])['required_calls_completed'])
        self.assertFalse(derive_scores(case, '{"answer":"opaque:17","explanation":" "}', calls)['explanation_present'])
        self.assertIsNone(derive_scores(case, '{bad', calls)['final_answer'])

    def test_v7_receipt_numeric_equivalence_is_exact(self):
        case = {'expected': {'answer': 'opaqueReceipt:126'}}
        for number in ('126', '126.0', '126.00', '1.26e2', '1.26E+2', '1260e-1',
                       '126.' + '0' * 252):
            with self.subTest(number=number):
                answer = 'opaqueReceipt:' + number
                result = answer_match(case, answer)
                self.assertTrue(result['answer_matches_expected'])
                self.assertEqual(result['answer_match_mode'], 'receipt_numeric_v1')
                self.assertEqual(result['answer_format_diagnostic'],
                                 'exact' if number == '126' else 'numeric_equivalent')
                fields = derive_scores(case, encode({'answer': answer, 'explanation': 'Checked sum.'}).decode(), [])
                self.assertEqual(fields['final_answer'], answer)

    def test_v7_numeric_faults_fail_closed(self):
        case = {'expected': {'answer': 'opaqueReceipt:126'}}
        bad_answers = ('wrongReceipt:126', 'opaquereceipt:126', 'opaqueReceipt:126:0',
                       'opaqueReceipt: 126', 'opaqueReceipt:126 ', ' opaqueReceipt:126',
                       'opaqueReceipt:126\n', 'opaqueReceipt:126.0000000000000000001',
                       'opaqueReceipt:125', 'opaqueReceipt:NaN', 'opaqueReceipt:Infinity',
                       'opaqueReceipt:Inf', 'opaqueReceipt:+126', 'opaqueReceipt:0126',
                       'opaqueReceipt:126.', 'opaqueReceipt:.126e3', 'opaqueReceipt:1_26',
                       'opaqueReceipt:126x', 'opaqueReceipt:١٢٦', 'opaqueReceipt:1e',
                       'opaqueReceipt:126e+', 'opaqueReceipt:1e' + '9' * 254,
                       'opaqueReceipt:126.' + '0' * 253, 'opaqueReceipt:', None, 126)
        for answer in bad_answers:
            with self.subTest(answer=answer):
                result = answer_match(case, answer)
                self.assertFalse(result['answer_matches_expected'])
                self.assertEqual(result['answer_format_diagnostic'], 'mismatch')

    def test_v7_absence_is_exact_and_explanation_remains_required(self):
        case = {'expected': {'answer': 'unavailable'}}
        self.assertEqual(answer_match(case, 'unavailable'), {
            'answer_matches_expected': True, 'answer_match_mode': 'exact_unavailable',
            'answer_format_diagnostic': 'exact'})
        for answer in ('Unavailable', 'unavailable ', 'unavailable:0', None):
            self.assertFalse(answer_match(case, answer)['answer_matches_expected'])
        present = {'expected': {'answer': 'receipt:126'}}
        for final in ('{bad', '{"answer":126,"explanation":"Checked"}',
                      '{"answer":"receipt:126.0","explanation":""}',
                      '{"answer":"receipt:126.0","explanation":"  "}',
                      '{"answer":"receipt:126.0"}'):
            fields = derive_scores(present, final, [])
            self.assertFalse(fields['answer_matches_expected'] and fields['explanation_present'])
        fields = derive_scores(present, '{"answer":"receipt:125","explanation":"Reasoning said126"}', [])
        self.assertFalse(fields['answer_matches_expected'])

    def test_strict_json(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":1e999}'):
            with self.assertRaises(ValueError):
                decode(raw)

    def test_transport_error_no_retry(self):
        count = []
        def fail(config, body, path):
            count.append(1)
            write_bytes(path, b'{partial')
            raise TimeoutError('synthetic interruption')
        directory = run_case(self.case, self.root / 'episodes', self.root / 'consumed.jsonl',
                             self.config, environment_factory=FakeEnvironment,
                             tool_schemas=[], transport=fail)
        self.assertEqual(count, [1])
        self.assertEqual((directory / 'response-000.json').read_bytes(), b'{partial')
        self.assertIn('interruption', decode((directory / 'terminal.json').read_bytes())['error'])


if __name__ == '__main__':
    unittest.main()
