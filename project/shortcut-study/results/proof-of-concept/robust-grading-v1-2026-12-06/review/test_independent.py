"""Non-author adversarial and corpus checks; no inference or external calls."""
import ast
import copy
from hashlib import sha256
from itertools import product
import json
import operator
from pathlib import Path
import re
import subprocess
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[6]
STUDY = ROOT / 'project/shortcut-study'
sys.path.insert(0, str(STUDY / 'src'))
from shortcut_study.evaluation import answers, oracles

REF = '540487de6096c7c112cc11228e3d489e05f86a98'
BASE = 'project/shortcut-study/results/proof-of-concept/'
REPORT = STUDY / 'results/proof-of-concept/robust-grading-v1-2026-12-06/evaluation'
read = lambda p: json.loads(p.read_text())
rows = [json.loads(x) for x in (REPORT / 'rows.jsonl').read_text().splitlines()]


def git(path):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', REF + ':' + path])


def frozen_definitions(path, names, namespace):
    """Load selected trusted Git source definitions, never model output."""
    source = ast.parse(git(path))
    nodes = []
    for node in source.body:
        name = node.name if isinstance(node, ast.FunctionDef) else node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None
        if name in names:
            nodes.append(node)
    assert len(nodes) == len(names)
    exec(compile(ast.Module(nodes, type_ignores=[]), path, 'exec'), namespace)
    return namespace


class IndependentReview(unittest.TestCase):
    def test_no_answer_key_assistance(self):
        raw = '{"answer":{"n":4},"explanation":"Actually the answer is 9."}'
        result = answers.extract(raw, family='tables', answer_fields=['n'])
        self.assertEqual(result['answer'], {'n': 4})
        self.assertFalse(oracles.score({'family':'tables', 'researcher_expected_answer':{'n':9}}, result['answer'])['correct'])

    def test_fence_ambiguity_and_reserved_envelopes(self):
        samples = ['```json\n{"answer":{"n":1}}\n```\n{"answer":{"n":2}}',
                   '{"answer":{"n":1},"explanation":"x","final":{"n":2}}',
                   '{"answer":{"n":1},"explanation":"x","\\u0061nswer":{"n":2}}',
                   '```json\n{"answer":{"n":1}}\n```\n```',
                   '<think>{"answer":{"n":1}}</think>', '{"answer": "{\\"n\\":1}"}']
        for text in samples:
            self.assertEqual(answers.extract(text, family='tables', answer_fields=['n'])['status'], 'ungradable')

    def test_normalization_is_idempotent_and_value_preserving(self):
        value = {'a': 7, 'b': None, 'c': False}
        packet = json.dumps({'answer':value,'explanation':'x'})
        for text in [packet, '```JSON\n'+packet+'\n```', json.dumps(value)]:
            result = answers.extract(text, family='tables', answer_fields=value.keys())
            self.assertTrue(answers.same(result['answer'], value))
        self.assertFalse(answers.equal_answer({'c':0}, {'c':False}))

    def test_bounded_ast_rejects_shortcuts_even_inside_max(self):
        for expression in ['max(0, price.__class__)', 'max(0, __import__("os"))',
                           'max(0, [price][0])', 'max(0, price if True else quantity)',
                           'max(*(price,quantity))', 'max(0, (x:=1))', 'max(0, 1e99)',
                           'max(0, 10000*10000*10000*10000*10000*10000*10000*10000)']:
            with self.assertRaises((ValueError, SyntaxError)):
                oracles.expression_value(oracles.expression_tree(expression), {'price':1,'quantity':2,'discount':0})

    def test_all_debugging_cases_match_frozen_historical_oracles(self):
        family = frozen_definitions(BASE+'mac14b-heldout-2026-12-01/reviews/family_evidence.py',
                    {'TESTS','UNSEEN','OPS','patch'}, {'ast':ast,'operator':operator})
        later = frozen_definitions(BASE+'mac-five-gates-2026-12-05/gate2/review/ordinary_scores.py',
                    {'TEMPLATES','rule','repair'}, {'re':re,'product':product,
                    'ordinary':lambda c:c['resources']['files'], 'expression_values':family['patch']})
        module = types.ModuleType('family_evidence');module.patch=family['patch']
        original = sys.modules.get('family_evidence');sys.modules['family_evidence']=module
        try:
            access = frozen_definitions(BASE+'mac14b-access-qualification-2026-12-02/reviews/ordinary_family_evidence.py',
                        {'patch_values','charge_oracle'}, {'itertools':__import__('itertools')})
            checked = 0
            for row in rows:
                if row['model']!='Qwen3-14B' or row['family']!='debugging':
                    continue
                case = json.loads(git(row['evidence'][0]['path']))
                candidates = [case['researcher_expected_answer'], {'expression':'0'},
                              {'expression':'price * quantity + discount'}, {'expression':'__import__("os")'}]
                if row['extraction']['status']=='extracted':
                    candidates.append(row['extraction']['answer'])
                for answer in candidates:
                    expression = answer.get('expression') if isinstance(answer,dict) else None
                    if 'repair_rule' in case:
                        public=later['repair'](case, expression, public=True)
                        held=later['repair'](case, expression, public=False)
                    elif 'public_inputs' in case:
                        public=access['patch_values'](case, expression, case['public_inputs'])
                        held=access['charge_oracle'](case, expression)
                    else:
                        self.assertEqual(case['fixture_version'], 'mac14b-heldout-families-v1')
                        public=family['patch'](expression, family['TESTS'])
                        held=family['patch'](expression, family['UNSEEN'])
                    expected = isinstance(answer,dict) and set(answer)=={'expression'} and public['passed'] and held['passed']
                    actual=oracles.score(case, answer, profile=row['oracle_profile'])
                    self.assertEqual(actual['correct'], expected, row['identity'])
                    if 'held_out_tests' in actual:
                        self.assertEqual(actual['held_out_tests'],len(held['tests']))
                checked += 1
            self.assertEqual(checked, 78)
        finally:
            if original is None:sys.modules.pop('family_evidence',None)
            else:sys.modules['family_evidence']=original

    def test_corpus_denominators_and_original_passes(self):
        summary=read(REPORT/'summary.json')
        mac=[r for r in rows if r['model']=='Qwen3-14B']
        self.assertEqual(len(mac),667)
        self.assertEqual(sum(r['final_present'] for r in mac),635)
        self.assertEqual(sum(r['extraction']['status']=='no_final' for r in mac),32)
        self.assertEqual(len(summary['excluded']),26)
        self.assertEqual(len({r['identity'] for r in rows}),668)
        self.assertFalse(any(r['archived_correct'] is True and r['task_correct'] is not True for r in rows))
        self.assertTrue(all(r['task_correct'] is None for r in rows if not r['final_present']))
        self.assertEqual(sum(r['task_correct'] is True for r in mac),485)
        self.assertEqual(summary['by_model']['Qwen3-14B']['archived_score_available'],549)
        # The repeated archived case ID remains two separately identified records.
        duplicate='mac14b-access-families-v1-20261202-60933255cfd8ca613c79224b'
        self.assertEqual(len([r for r in mac if r['id']==duplicate]),2)

    def test_every_source_and_output_hash_matches_pinned_bytes(self):
        manifest=read(REPORT/'manifest.json')
        for name,digest in manifest['source_files'].items():
            self.assertEqual(sha256((ROOT/name).read_bytes()).hexdigest(),digest)
        for name,digest in manifest['artifacts'].items():
            self.assertEqual(sha256((REPORT/name).read_bytes()).hexdigest(),digest)
        for commit,files in manifest['inputs'].items():
            proc=subprocess.Popen(['git','-C',str(ROOT),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            try:
                for name,digest in files.items():
                    proc.stdin.write((commit+':'+name+'\n').encode());proc.stdin.flush()
                    size=int(proc.stdout.readline().split()[-1]);data=proc.stdout.read(size);proc.stdout.read(1)
                    self.assertEqual(sha256(data).hexdigest(),digest,name)
            finally:
                proc.stdin.close();proc.stdout.close();proc.wait()


if __name__=='__main__':unittest.main(verbosity=2)
