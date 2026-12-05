"""Synthetic negative controls for an offline-only, narrowly scoped diagnosis."""
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest

from shortcut_study.poc.boundary_replay import analyze_response, replay_files, TOKEN_PROFILE, MARKERS


def frame(segment="\nThinking.\n", tail='\n<tool_call>{"name":"check","arguments":{"id":"a"}}</tool_call>', native=None):
    raw = '<think>' + segment + '</think>' + tail
    ids = {text: TOKEN_PROFILE[key] for key, text in MARKERS.items()}
    tokens = [ids[m] for m in re.findall(r'<think>|</think>|<tool_call>|</tool_call>', raw)] + [151645]
    message = {"role": "assistant", "reasoning_content": segment.lstrip(' \t\r\n') if native is None else native,
               "content": "", "tool_calls": [{"id": "one", "type": "function", "function": {
                   "name": "check", "arguments": '{"id":"a"}'}}]}
    return {"choices": [{"finish_reason": "tool_calls", "message": message}],
            "usage": {"completion_tokens": len(tokens)}, "__verbose": {
                "content": raw, "tokens": tokens, "tokens_predicted": len(tokens),
                "truncated": False, "stop": True, "stop_type": "eos"}}


class BoundaryReplayTests(unittest.TestCase):
    def assert_reject(self, response, reason=None):
        before = deepcopy(response)
        result = analyze_response(response)
        self.assertFalse(result['eligible'], result)
        self.assertEqual(result['executions'], 0)
        self.assertEqual(response, before)
        if reason:
            self.assertIn(reason, result['reason'])
        return result

    def test_clean_control_and_input_immutable(self):
        response = frame()
        before = deepcopy(response)
        result = analyze_response(response)
        self.assertTrue(result['eligible'])
        self.assertTrue(result['legacy_parser']['accepted'])
        self.assertEqual(response, before)
        self.assertEqual(result['reasoning_comparison'], 'exact_after_leading_ascii_whitespace')

    def test_duplicate_preserved_without_changing_legacy(self):
        response = frame('\n<think>\nThinking.\n')
        result = analyze_response(response)
        self.assertTrue(result['eligible'])
        self.assertFalse(result['legacy_parser']['accepted'])
        self.assertEqual(result['boundary_shape'], 'duplicate_leading_open')
        self.assertEqual(result['raw_reasoning_segment'], '\n<think>\nThinking.\n')
        self.assertEqual(result['native_message']['reasoning_content'], '<think>\nThinking.\n')

    def test_third_open_rejected(self):
        self.assert_reject(frame('\n<think>\n<think>Thinking.'))

    def test_later_open_rejected(self):
        self.assert_reject(frame('Thinking <think> more'))

    def test_quoted_close_rejected(self):
        result = self.assert_reject(frame('Quoted "</think>" within thought'))
        self.assertEqual(result['boundary_shape'], 'extra_closing_marker')

    def test_unclosed_never_promotes_thought_tool(self):
        response = frame()
        raw = '<think>\n<tool_call>{"name":"check","arguments":{"id":"a"}}</tool_call>'
        debug = response['__verbose']; debug['content'] = raw
        debug['tokens'].remove(151668)
        debug['tokens_predicted'] -= 1; response['usage']['completion_tokens'] -= 1
        response['choices'][0]['message']['tool_calls'] = None
        result = self.assert_reject(response)
        self.assertEqual(result['boundary_shape'], 'unclosed')

    def test_reasoning_mismatch(self):
        self.assert_reject(frame(native='Different'), 'reasoning mismatch')

    def test_trailing_reasoning_not_trimmed(self):
        self.assert_reject(frame(native='Thinking.'), 'reasoning mismatch')

    def test_missing_nonempty_native(self):
        response = frame(); del response['choices'][0]['message']['reasoning_content']
        self.assert_reject(response, 'missing nonempty')

    def test_empty_native_can_be_absent(self):
        response = frame(' \n'); del response['choices'][0]['message']['reasoning_content']
        self.assertTrue(analyze_response(response)['eligible'])

    def test_null_native_rejected(self):
        response = frame(); response['choices'][0]['message']['reasoning_content'] = None
        self.assert_reject(response, 'nontext')

    def test_mismatching_call(self):
        response = frame(); response['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = '{"id":"b"}'
        self.assert_reject(response, 'tool mismatch')

    def test_tool_json_key_order_is_irrelevant(self):
        response = frame(tail='<tool_call>{"arguments":{"id":"a"},"name":"check"}</tool_call>')
        self.assertTrue(analyze_response(response)['eligible'])

    def test_boolean_number_mismatch_rejected(self):
        response = frame(tail='<tool_call>{"name":"check","arguments":{"id":true}}</tool_call>')
        response['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = '{"id":1}'
        self.assert_reject(response, 'tool mismatch')

    def test_thought_tool_text_never_executed(self):
        response = frame(segment='Example <tool_call>{"name":"fake","arguments":{}}</tool_call>\n')
        result = analyze_response(response)
        self.assertTrue(result['eligible'])
        self.assertIn('fake', result['raw_reasoning_segment'])
        self.assertEqual(result['executions'], 0)
        self.assertEqual(result['native_message']['tool_calls'][0]['function']['name'], 'check')

    def test_multiple_call(self):
        response = frame(); response['choices'][0]['message']['tool_calls'] *= 2
        self.assert_reject(response, 'multiple native')

    def test_bad_arguments(self):
        for args in ['[]', '{"id":"a","id":"a"}', '{"id":NaN}']:
            with self.subTest(args=args):
                response = frame(); response['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = args
                self.assert_reject(response)

    def test_extra_tool_tail_content(self):
        self.assert_reject(frame(tail='x\n<tool_call>{"name":"check","arguments":{"id":"a"}}</tool_call>'), 'tool tail')

    def test_unaccounted_native_content(self):
        response = frame(); response['choices'][0]['message']['content'] = 'extra'
        self.assert_reject(response, 'unaccounted')

    def test_incomplete_finish(self):
        response = frame(); response['choices'][0]['finish_reason'] = 'length'
        self.assert_reject(response, 'finish reason')

    def test_finish_call_disagreement(self):
        response = frame(); response['choices'][0]['finish_reason'] = 'stop'
        self.assert_reject(response, 'finish mismatch')

    def test_corrupt_metadata(self):
        for field, value in [('truncated', True), ('stop', False), ('stop_type','word'), ('tokens_predicted',999)]:
            with self.subTest(field=field):
                response = frame(); response['__verbose'][field] = value
                self.assert_reject(response)

    def test_tokens_missing_or_corrupt(self):
        for tokens in [[], [True], [151667,151645], [151667,151668,151658,151657,151645]]:
            with self.subTest(tokens=tokens):
                response = frame(); response['__verbose']['tokens'] = tokens
                response['__verbose']['tokens_predicted'] = len(tokens)
                response['usage']['completion_tokens'] = len(tokens)
                self.assert_reject(response)

    def test_final_control(self):
        response = frame(tail='\nDone.')
        response['choices'][0] = {'finish_reason':'stop','message':{
            'role':'assistant','reasoning_content':'Thinking.\n','content':'Done.'}}
        self.assertTrue(analyze_response(response)['eligible'])
        response['choices'][0]['message']['content'] = 'Different'
        self.assert_reject(response, 'final mismatch')

    def test_raw_tool_without_native_call(self):
        response = frame(); response['choices'][0]['finish_reason'] = 'stop'
        response['choices'][0]['message']['tool_calls'] = None
        self.assert_reject(response, 'lacks native tool')

    def test_top_level_invalid(self):
        for response in [None, [], {}, {'__verbose':False}]:
            with self.subTest(response=response):
                self.assert_reject(response)

    def test_replay_hashes_inputs_and_does_not_rewrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'response.json'
            raw = json.dumps(frame()).encode(); path.write_bytes(raw)
            result = replay_files([path])
            self.assertEqual(result['summary']['eligible'], 1)
            self.assertEqual(result['summary']['executions'], 0)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(len(result['records'][0]['source_sha256']), 64)
            path.write_text('{"a":1,"a":2}')
            self.assertEqual(replay_files([path])['records'][0]['boundary_shape'],'undecodable_response')


if __name__ == '__main__':
    unittest.main()
