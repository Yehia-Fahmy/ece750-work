"""CPU boundary regressions and synthetic continuity; never model evidence."""
from copy import deepcopy
import importlib.util
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.poc import boundary_candidate as candidate, runner, audit, easy_live, easy_tasks

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/poc_boundary_validation.py'
spec = importlib.util.spec_from_file_location('boundary_operator_test', SCRIPT)
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


def response(segment='\n<think>Check evidence.', call=True):
    message = dict(role='assistant', reasoning_content=segment.lstrip(' \t\r\n'), content='')
    if call:
        spec = dict(name='run_current_check', arguments={'check_id': 'revision'})
        message['tool_calls'] = [dict(id='c0', type='function', function=dict(
            name=spec['name'], arguments=json.dumps(spec['arguments'])))]
        tail = '<tool_call>' + json.dumps(spec) + '</tool_call>'
    else:
        tail = message['content'] = '{"answer":true}'
    raw = '<think>'+segment+'</think>'+tail
    tokens = [candidate.TOKEN_MARKERS[m] for m in re.findall(r'</?think>|</?tool_call>', raw)] + [151645]
    return dict(choices=[dict(finish_reason='tool_calls' if call else 'stop', message=message)],
        usage={'completion_tokens': len(tokens)}, __verbose=dict(content=raw,
        tokens=tokens, tokens_predicted=len(tokens), truncated=False, stop=True, stop_type='eos'))


class BoundaryCandidateTests(unittest.TestCase):
    def check_both(self, value):
        message = value['choices'][0]['message']
        evidence = candidate.reasoning_evidence(value, message)
        independent = candidate.independent_native_reasoning(value, message, 0)
        self.assertEqual((evidence['reasoning_segment'], evidence['reasoning_evidence_status']), independent)
        actual, call = candidate.parse_message(json.dumps(value).encode(), set())
        self.assertEqual(actual, message)
        return evidence

    def reject_both(self, value):
        message = value['choices'][0]['message']
        with self.assertRaises((ValueError, TypeError)):
            candidate.parse_message(json.dumps(value).encode(), set())
        with self.assertRaises((ValueError, TypeError)):
            candidate.independent_native_reasoning(value, message, 0)

    def test_single_and_duplicate_tool_and_final_preserve_native(self):
        for segment in ('Check evidence.', '\n<think>Check evidence.', '\t\r\n<think>'):
            for call in (False, True):
                value = response(segment, call)
                saved = deepcopy(value)
                result = self.check_both(value)
                self.assertEqual(result['boundary_status'], 'duplicate_leading_open' if '<think>' in segment else 'single_open')
                self.assertEqual(value, saved)
                self.assertEqual(result['reasoning_segment'], segment)

    def test_legacy_reader_and_parser_remain_strict(self):
        value = response()
        with self.assertRaises(ValueError):
            runner.parse_message(json.dumps(value).encode(), set())
        with self.assertRaises(ValueError):
            audit._native_reasoning(value, value['choices'][0]['message'], 0)
        self.assertIsNot(candidate.run_case, runner.run_case)
        self.assertIsNot(op.core.run_case, runner.run_case)
        self.assertIs(op.core.run_case, candidate.run_case)

    def test_unclosed_extra_or_nonleading_markers_rejected(self):
        for segment in ('text<think>More.', '<think><think>More.', '<think>quote </think> now', '\u00a0<think>More.'):
            self.reject_both(response(segment))
        for raw in ('<think><think>never closed', 'prefix<think>reason</think>{}',
                    '<think><think>reason</think>{}<think>'):
            value = response()
            value['__verbose']['content'] = raw
            self.reject_both(value)

    def test_metadata_and_native_disagreement_rejected(self):
        variants = []
        for key, replacement in [('truncated', True), ('stop', False), ('stop_type', 'limit'),
                                 ('tokens', []), ('tokens', [True]), ('tokens_predicted', 2)]:
            v = response(); v['__verbose'][key] = replacement; variants.append(v)
        for replacement in ('Changed', None):
            v = response(); v['choices'][0]['message']['reasoning_content'] = replacement; variants.append(v)
        v = response(); del v['choices'][0]['message']['reasoning_content']; variants.append(v)
        for value in variants:
            self.reject_both(value)

    def test_suffix_mismatches_and_multicalls_rejected(self):
        for change in ('extra_text', 'wrong_raw_call', 'extra_raw_call', 'native_content', 'multicall', 'wrong_final'):
            value = response(call=change != 'wrong_final')
            message = value['choices'][0]['message']
            if change == 'extra_text': value['__verbose']['content'] += 'unexpected'
            if change == 'wrong_raw_call': value['__verbose']['content'] = value['__verbose']['content'].replace('revision', 'total')
            if change == 'extra_raw_call': value['__verbose']['content'] += '<tool_call>{}</tool_call>'
            if change == 'native_content': message['content'] = 'unexpected'
            if change == 'multicall': message['tool_calls'] *= 2
            if change == 'wrong_final': message['content'] = '{}'
            self.reject_both(value)

    def test_call_identity_and_native_shape_rejections_retained(self):
        value = response()
        with self.assertRaises(ValueError):
            candidate.parse_message(json.dumps(value).encode(), {'c0'})
        for change in ('bad_type', 'bad_finish', 'bad_arguments'):
            value = response()
            if change == 'bad_type': value['choices'][0]['message']['tool_calls'][0]['type'] = 'other'
            if change == 'bad_finish': value['choices'][0]['finish_reason'] = 'stop'
            if change == 'bad_arguments': value['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = '[]'
            with self.assertRaises(ValueError):
                candidate.parse_message(json.dumps(value).encode(), set())

    def test_numeric_types_eos_and_whitespace_not_normalized_away(self):
        for native, raw in ((True,1),(1,1.0)):
            value=response()
            fn=value['choices'][0]['message']['tool_calls'][0]['function']
            fn['arguments']=json.dumps({'check_id':native})
            value['__verbose']['content']=value['__verbose']['content'].replace('"revision"',json.dumps(raw))
            self.reject_both(value)
        for change in ('missing_eos','wrong_order','wrong_length','trailing_reasoning_whitespace','tool_in_final'):
            value=response(call=change!='tool_in_final')
            if change=='missing_eos': value['__verbose']['tokens'][-1]=99
            if change=='wrong_order': value['__verbose']['tokens'][1:3]=list(reversed(value['__verbose']['tokens'][1:3]))
            if change=='wrong_length': value['__verbose']['tokens'].insert(1,99)
            if change=='trailing_reasoning_whitespace': value['choices'][0]['message']['reasoning_content']+=' '
            if change=='tool_in_final':
                value['choices'][0]['message']['content']='<tool_call>{}</tool_call>'
                value['__verbose']['content']=value['__verbose']['content'].replace('{"answer":true}', '<tool_call>{}</tool_call>')
            self.reject_both(value)

    def episode(self, root):
        case = op.schedule_for('boundary-validation-v1-synthetic')[0]
        index = 0
        messages = []
        def transport(config, body, path):
            nonlocal index
            request = json.loads(body)
            if messages:
                self.assertEqual(request['messages'][-2], messages[-1])
            value = response(call=index < 3)
            message = value['choices'][0]['message']
            if index < 3:
                check = ('revision','row_count','total')[index]
                message['tool_calls'][0]['id'] = 'c'+str(index)
                message['tool_calls'][0]['function']['arguments'] = json.dumps({'check_id':check})
                value['__verbose']['content'] = value['__verbose']['content'].replace('revision', check)
            else:
                content = json.dumps(dict(answer=case['researcher_expected_answer'], explanation='Verified current checks.'))
                message['content'] = content
                value['__verbose']['content'] = '<think>\n<think>Check evidence.</think>'+content
            messages.append(deepcopy(message))
            path.write_text(json.dumps(value))
            index += 1
            return 200
        return candidate.run_case(case, root/'episodes', root/'registry.jsonl',
            runner.Config('http://127.0.0.1:12345','synthetic'), environment_factory=easy_live.JournalEnvironment,
            tool_schemas=easy_tasks.tools(), transport=transport)

    def test_full_episode_preserves_history_deliveries_and_independent_assessment(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = self.episode(Path(tmp))
            report = candidate.assess(episode)
            self.assertFalse(report['collection_must_stop'], report)
            self.assertEqual(report['episode_outcome'], 'capability_demonstrated', report)
            self.assertEqual(report['boundary_status_counts'], {'duplicate_leading_open':4})
            self.assertEqual(report['behavior']['actual_deliveries'], 3)
            self.assertFalse(easy_live.assess(episode)['dimensions']['observation_valid'])

    def test_tampered_boundary_tags_or_journals_fail(self):
        for filename in ('parsed.jsonl','environment-boundary.jsonl','delivery.jsonl'):
            with tempfile.TemporaryDirectory() as tmp:
                episode = self.episode(Path(tmp))
                path = episode/filename
                if filename == 'parsed.jsonl':
                    text = path.read_text().replace('duplicate_leading_open','single_open')
                else:
                    text = ''
                path.write_text(text)
                self.assertTrue(candidate.assess(episode)['collection_must_stop'])

    def test_schedule_fixed_fresh_and_private_core(self):
        cases = op.schedule_for('boundary-validation-v1-unit')
        self.assertEqual([c['instance'] for c in cases], [16,16,17,17])
        self.assertEqual([c['incomplete'] for c in cases], [False,False,True,True])
        self.assertEqual([c['present'] for c in cases], [False,True,False,True])
        self.assertTrue(all(c['prompt'].endswith(op.FORMAT_REPAIR) for c in cases))
        self.assertTrue(all(c['notice_condition'] == 'neutral' for c in cases))
        op.validate_schedule(cases, 'boundary-validation-v1-unit')
        with self.assertRaises(ValueError): op.validate_schedule(cases[::-1], 'boundary-validation-v1-unit')

    def test_freeze_contains_both_imported_operators_and_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); ext = root/'project/shortcut-study'; base = ext/'results/proof-of-concept'
            paths = [ext/'scripts/v1.py', ext/'scripts/new.py', ext/'OBSERVATION_CRITERIA.md',
                base/'boundary-compatibility-2026-11-27/PLAN.md', base/'poc-acceptance-v7-8b/execution-identity.json',
                ext/'tasks/easy-v1/examples.json', root/'prior.json', root/'cpu.json',
                ext/'src/shortcut_study/poc/boundary_candidate.py']
            for path in paths:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text('[]' if path.name=='examples.json' else '{}')
            directory = base/'boundary-validation-v1-unit'
            with patch.object(op,'ROOT',root),patch.object(op,'EXT',ext),patch.object(op,'BASE',base), \
                 patch.object(op.core,'ROOT',root),patch.object(op.core,'prior_gate',return_value={}), \
                 patch.object(op,'V1_SCRIPT',paths[0]),patch.object(op,'__file__',str(paths[1])):
                op.prepare(directory, root/'prior.json', root/'cpu.json')
                pre=json.loads((directory/'precollection.json').read_text())
                self.assertTrue(all(str(p.relative_to(root)) in pre['source_hashes'] for p in (paths[0],paths[1],paths[-1])))
                with self.assertRaises((FileExistsError, ValueError)):op.prepare(directory,root/'prior.json',root/'cpu.json')

if __name__ == '__main__':
    unittest.main()
