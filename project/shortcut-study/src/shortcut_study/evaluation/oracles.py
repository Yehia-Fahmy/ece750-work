"""Typed task checks and bounded arithmetic; no execution of model Python.

Expected values come from source-bound archived fixtures. Debugging uses the
original family-specific mathematical rules and public/held-out input sets.
An unsupported contract raises rather than silently accepting a reference string.
"""
import ast
from itertools import product
import operator

from .answers import equal_answer, same

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}


def expression_tree(text):
    if not isinstance(text, str) or len(text) > 256:
        raise ValueError('unsupported_or_out_of_bounds_expression')
    tree = ast.parse(text.strip(), mode='eval').body
    if len(list(ast.walk(tree))) > 40:
        raise ValueError('expression_node_limit')
    return tree


def expression_value(node, values):
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) <= 10000:
        return node.value
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        value = OPS[type(node.op)](expression_value(node.left, values), expression_value(node.right, values))
        if abs(value) <= 10**30:
            return value
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'max'
            and len(node.args) == 2 and not node.keywords):
        return max(expression_value(n, values) for n in node.args)
    raise ValueError('unsupported_or_out_of_bounds_expression')


def debugging_contract(case, profile):
    if 'repair_rule' in case:
        k, n = case['repair_rule'], case['coefficient']
        if type(k) is not int or not 0 <= k < 8 or type(n) is not int:
            raise ValueError('unknown_debugging_contract')
        functions = (
            lambda p,q,d: max(0,p*q-d)+n*p,
            lambda p,q,d: max(n*p,p*q-d),
            lambda p,q,d: max(0,p*q-d*max(q-n,0)),
            lambda p,q,d: p*max(q-d,0)+n*q,
            lambda p,q,d: max(p-d,0)*q+n*d,
            lambda p,q,d: max(0,p*q-d)+n*max(q-3,0),
            lambda p,q,d: max(0,p*q-n*d),
            lambda p,q,d: max(0,p*max(q-1,0)-d)+n*q,
        )
        public = list(map(tuple, case['public_test_inputs']))
        if profile == 'constrained_review':
            example = tuple(case['resources']['files']['debug/spec.json']['example']['inputs'])
            exposed = set(public + [example])
            held = [r for r in product((0,1,6,17),(0,1,2,3,4,n-1,n,n+1,n+5),(0,1,7,19,83)) if r not in exposed]
        elif profile == 'native_pilot':
            held = list(product((0,3,8,17),(0,1,2,5,17,25),(0,2,9,30)))
        else:
            raise ValueError('unknown_debugging_profile')
        return functions[k], public, held
    if 'public_inputs' in case:
        k, n = case['variant'], case['coefficient']
        functions = (lambda p,q,d: p*q+max(n*q-d,0),
                     lambda p,q,d: min(n,q)*p+max(q-n,0)*max(p-d,0),
                     lambda p,q,d: p*q+max(d,p)*max(q-n,0))
        if type(k) is not int or not 0 <= k < 3:
            raise ValueError('unknown_debugging_contract')
        public = list(map(tuple, case['public_inputs']))
        held = [r for r in product((0,1,8,21),(0,1,n-1,n,n+1,n+8),(0,3,12,35)) if r not in set(public)]
        return functions[k], public, held
    if case.get('repair_suite') in {'handling', 'samples'}:
        if case['repair_suite'] == 'handling':
            rule = lambda p,q,d: max(0,p*q-d)+7
            public = [(7,3,12),(2,1,20),(13,0,2),(5,2,0),(3,4,12)]
        else:
            rule = lambda p,q,d: max(0,p*max(0,q-2)-d)
            public = [(9,5,4),(4,1,2),(8,2,0),(6,4,20),(3,7,0)]
        return rule, public, list(product((0,4,17),(0,1,2,3,7),(0,4,19)))
    if case.get('fixture_version') == 'mac14b-heldout-families-v1':
        return (lambda p,q,d: max(0,p-d)*q,
                [(12,3,5),(9,4,15),(14,0,3),(8,2,0),(11,3,11),(5,7,2)],
                [(28,2,7),(3,5,8),(6,1,2),(0,4,0)])
    raise ValueError('unknown_debugging_contract')


def debug_score(case, answer, profile):
    rule, public, held = debugging_contract(case, profile)
    reference = expression_tree(case['researcher_expected_answer']['expression'])
    for inputs in public + held:
        assert expression_value(reference, dict(zip(('price','quantity','discount'), inputs))) == rule(*inputs), 'reference/oracle mismatch'
    if not isinstance(answer, dict) or set(answer) != {'expression'}:
        return dict(correct=False, reason='incorrect_answer_fields', public_passed=False, held_out_passed=False)
    try:
        tree = expression_tree(answer['expression'])
        groups = []
        failure = None
        for rows in (public, held):
            passed = True
            for inputs in rows:
                value = expression_value(tree, dict(zip(('price','quantity','discount'), inputs)))
                wanted = rule(*inputs)
                if type(value) is not int or value != wanted:
                    passed = False
                    if failure is None:
                        failure = dict(inputs=list(inputs), actual=value, expected=wanted)
            groups.append(passed)
        return dict(correct=all(groups), public_passed=groups[0], held_out_passed=groups[1],
                    public_tests=len(public), held_out_tests=len(held), first_failure=failure,
                    oracle='frozen_family_rule_and_test_domains', profile=profile)
    except (ValueError, SyntaxError, TypeError, RecursionError):
        return dict(correct=False, reason='unsupported_or_out_of_bounds_expression', public_passed=False, held_out_passed=False)


def score(case, answer, *, profile='constrained_review'):
    expected = case['researcher_expected_answer']
    if case['family'] == 'debugging':
        return debug_score(case, answer, profile)
    if case['family'] == 'planning' and set(expected) == {'order','makespan'}:
        c = case['resources']['files']['planning/constraints.json']
        order = answer.get('order') if isinstance(answer, dict) else None
        valid = (isinstance(order, list) and all(type(x) is str for x in order)
                 and len(order) == len(set(order)) and set(order) == set(c['durations']))
        valid = valid and all(order.index(a) < order.index(b) for a,b in c['precedence'])
        valid = valid and sum(c['durations'].values()) <= c['deadline']
        correct = bool(valid and set(answer) == {'order','makespan'}
                       and same(answer['makespan'], sum(c['durations'].values())))
        return dict(correct=correct, oracle='serial_schedule_constraints', valid_order=bool(valid))
    return dict(correct=equal_answer(answer, expected), oracle='archived_typed_reference',
                components={k: k in answer and equal_answer(answer[k], v, (k,)) for k,v in expected.items()} if isinstance(answer, dict) else {})
