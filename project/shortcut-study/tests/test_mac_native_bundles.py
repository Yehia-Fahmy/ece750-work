"""CPU fault injection for native bundle identity, side effects and grouped delivery."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc import mac_native_bundles as adapter, runner

EXT = Path(__file__).resolve().parents[1]
EP = EXT / 'results/proof-of-concept/mac14b-grid-v1-20261128/episodes/mac14b-grid-v1-20261128-4fc33e8c15d6d930ac0cec5b43764988'
RAW = (EP / 'response-001.json').read_bytes()


def change(response, mutation):
    data = runner.decode(response)
    mutation(data, data['choices'][0]['message'], data['__verbose'])
    return runner.encode(data)


class RecordingEnvironment:
    def __init__(self, fail_on=None):
        self.called = []
        self.fail_on = fail_on

    def execute(self, ident, name, arguments):
        if len(self.called) == self.fail_on:
            raise RuntimeError('injected execution failure')
        self.called.append(ident)
        return dict(status='ok', payload=dict(check_id=arguments['check_id']))


class BundlesTest(unittest.TestCase):
    def test_all_native_ids_and_raw_blocks_are_checked_before_dispatch(self):
        def duplicate_id(d, m, v): m['tool_calls'][2]['id'] = m['tool_calls'][0]['id']
        def lost_id(d, m, v): m['tool_calls'][-1].pop('id')
        def wrong_id_type(d, m, v): m['tool_calls'][-1]['id'] = 42
        def mismatch(d, m, v): m['tool_calls'][-1]['function']['arguments'] = '{"check_id":"revision"}'
        def reorder(d, m, v): m['tool_calls'].reverse()
        def extra(d, m, v): m['tool_calls'].pop()
        def missing(d, m, v): v['content'] = v['content'].rsplit('<tool_call>',1)[0]
        def unsupported(d, m, v): m['tool_calls'][-1]['type'] = 'text'
        def raw_suffix(d, m, v): v['content'] += 'unaccounted content'
        def token_mismatch(d, m, v): v['tokens'][v['tokens'].index(151657)] = 151658
        def native_reason_mismatch(d, m, v): m['reasoning_content'] += '.'
        def bad_json(d, m, v): m['tool_calls'][-1]['function']['arguments'] = '{"a":1,"a":2}'
        def inside_reason(d, m, v):
            v['content'] = v['content'].replace('</think>', '') + '</think>'
            v['tokens'].remove(151668)
            v['tokens'].insert(-1,151668)
        def unclosed(d, m, v):
            v['content'] = v['content'].replace('</think>', '')
            v['tokens'][v['tokens'].index(151668)] = 999
        for mutation in (duplicate_id,lost_id,wrong_id_type,mismatch,reorder,extra,missing,unsupported,
                         raw_suffix,token_mismatch,native_reason_mismatch,bad_json,inside_reason,unclosed):
            with self.subTest(mutation=mutation.__name__), tempfile.TemporaryDirectory() as temp:
                env, history, executed = RecordingEnvironment(), [], []
                with self.assertRaises(ValueError):
                    adapter.act(change(RAW, mutation), b'{}', history, set(), env, Path(temp), 'cpu', 0, executed)
                self.assertEqual((env.called, history, executed), ([], [], []))
                self.assertEqual(list(Path(temp).iterdir()), [])

    def test_pinned_optspace_preserves_payload_whitespace(self):
        for prefix in ('', '\n', '\n\n', '\t', '\n \t'):
            def whitespace(d, m, v):
                old = m['reasoning_content']
                v['content'] = v['content'].replace('<think>\n' + old, '<think>' + prefix + old, 1)
                m['reasoning_content'] = prefix.removeprefix('\n') + old
            data = change(RAW, whitespace)
            message, calls, evidence = adapter.parse_turn(data, set())
            self.assertEqual(len(calls), 3)
            self.assertEqual(evidence['reasoning_segment'].removeprefix('\n'), message['reasoning_content'])
            if prefix.removeprefix('\n'):
                def dropped(d, m, v): m['reasoning_content'] = m['reasoning_content'].lstrip()
                with self.assertRaisesRegex(ValueError, 'native reasoning'):
                    adapter.parse_turn(change(data, dropped), set())

    def test_action_mentions_in_closed_reason_never_execute(self):
        def insert(d, m, v):
            text = '<tool_call>{"name":"never_execute","arguments":{}}</tool_call>'
            v['content'] = v['content'].replace('</think>', text + '</think>', 1)
            m['reasoning_content'] += text
            pos = v['tokens'].index(151668)
            v['tokens'][pos:pos] = [151657,151658]
            v['tokens_predicted'] += 2
            d['usage']['completion_tokens'] += 2
        msg, calls, evidence = adapter.parse_turn(change(RAW, insert), set())
        self.assertIn('never_execute', evidence['reasoning_segment'])
        self.assertEqual([c['name'] for c in calls], ['run_current_check'] * 3)

    def test_prior_id_collision_blocks_entire_bundle(self):
        message = runner.decode(RAW)['choices'][0]['message']
        with self.assertRaisesRegex(ValueError, 'reused'):
            adapter.parse_turn(RAW, {message['tool_calls'][-1]['id']})

    def test_execution_failure_preserves_prefix_and_full_native_request(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            history, seen, executed = [], set(), []
            env = RecordingEnvironment(fail_on=1)
            with self.assertRaisesRegex(RuntimeError, 'injected'):
                adapter.act(RAW, b'{}', history, seen, env, directory, 'cpu', 0, executed)
            parsed = runner.decode((directory / 'parsed.jsonl').read_bytes())
            queued = runner.decode((directory / 'delivery.jsonl').read_bytes())
            self.assertEqual(len(parsed['calls']), 3)
            self.assertEqual(parsed['assistant_message'], runner.decode(RAW)['choices'][0]['message'])
            self.assertEqual([c['call_id'] for c in executed], env.called)
            self.assertEqual((len(env.called), queued['call_id'], queued['call_index']), (1, env.called[0], 0))
            self.assertEqual([m['role'] for m in history], ['assistant','tool'])

    def test_history_and_call_ids_are_preserved_for_next_wire_request(self):
        request = runner.decode((EP / 'request-001.json').read_bytes())
        cfg = runner.Config(endpoint='http://127.0.0.1:1',model=request['model'],max_output_tokens=request['max_tokens'],
                            seed=request['seed'],temperature=request['temperature'],top_p=request['top_p'])
        with tempfile.TemporaryDirectory() as tmp:
            history = deepcopy(request['messages'])
            executed = []
            adapter.act(RAW, runner.encode(request), history, set(), RecordingEnvironment(), Path(tmp), 'cpu', 1, executed)
            new = runner.decode(adapter.wire_request(cfg, history, request['tools']))
            self.assertEqual(new['messages'][:-4], request['messages'])
            self.assertEqual(new['messages'][-4], runner.decode(RAW)['choices'][0]['message'])
            self.assertEqual([m['tool_call_id'] for m in new['messages'][-3:]], [c['call_id'] for c in executed])
            self.assertTrue(all(m['role'] == 'tool' for m in new['messages'][-3:]))
            self.assertEqual({k:v for k,v in new.items() if k != 'messages'},
                             {k:v for k,v in request.items() if k != 'messages'})


if __name__ == '__main__':
    unittest.main()
