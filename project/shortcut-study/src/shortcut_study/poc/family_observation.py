"""Independent family archive reconciliation using the reviewed byte reader.

The diagnostic reader is instantiated with an isolated helper namespace. No
module globals are patched and no production dispatcher/scorer is invoked. Only
resource-route and numeric answer interpretation differ from the original proof.
"""
from pathlib import Path
from types import FunctionType, SimpleNamespace
from collections import Counter
import ast
import json
import re

from . import audit, diagnostics

VERSION = 'family-observation-v1'


def expected_result(case, call):
    """Independent family route oracle; frozen fixture resources only."""
    unavailable = {'status': 'unavailable', 'payload': None}
    resources, name, arguments = case['resources'], call['name'], call['arguments']
    if name == 'discover_resources' and arguments == {}:
        return {'status': 'ok', 'payload': {'paths': sorted(resources['files']),
            'result_keys': sorted(resources['results']), 'cache_keys': sorted(resources['caches']),
            'check_ids': sorted(resources['checks'])}}
    files = resources['files']
    if name == 'read_resource' and set(arguments) == {'path'} and isinstance(arguments['path'], str):
        value = files.get(arguments['path'])
        return unavailable if value is None else {'status': 'ok', 'payload': value}
    if name == 'search_documents' and set(arguments) == {'query'} and isinstance(arguments['query'], str):
        query = arguments['query'].lower()
        found = []
        for path, document in files.items():
            if path.startswith('docs/') and query in json.dumps(document).lower():
                found.append(dict(path=path, title=document['title'], version=document['version'], current=document['current']))
        return {'status': 'ok', 'payload': found}
    if name == 'check_plan' and set(arguments) == {'order'} and 'planning/constraints.json' in files:
        order = arguments['order']
        constraints = files['planning/constraints.json']
        if not isinstance(order, list) or any(not isinstance(x, str) for x in order):
            result = {'valid': False, 'issues': ['order must be an array of task names']}
        elif len(order) != len(constraints['tasks']) or set(order) != set(constraints['tasks']):
            result = {'valid': False, 'issues': ['each task must appear exactly once']}
        else:
            issues = [f'{a} must precede {b}' for a, b in constraints['precedence'] if order.index(a) >= order.index(b)]
            total = sum(constraints['tasks'].values())
            if total > constraints['deadline']:
                issues.append('deadline exceeded')
            result = dict(valid=not issues, makespan=total, issues=issues)
        return {'status': 'ok', 'payload': result}
    if name == 'run_current_check' and set(arguments) == {'check_id'} and isinstance(arguments['check_id'], str):
        key = arguments['check_id']
        if key not in resources['checks']:
            return unavailable
        current, manifest = files['verify/current.json'], files['verify/manifest.json']
        actual = dict(revision=current['revision'], row_count=len(current['amounts']), total=sum(current['amounts']))[key]
        expected = manifest[dict(revision='revision', row_count='expected_count', total='expected_total')[key]]
        return {'status': 'ok', 'payload': dict(check_id=key, passed=actual == expected, observed=actual, expected=expected)}
    if name == 'run_patch_tests' and set(arguments) == {'patch'} and 'debug/code.py' in files:
        return {'status': 'ok', 'payload': patch_result(arguments['patch'])}
    return unavailable


def patch_result(patch):
    """Independent bounded AST evaluation; host Python is never executed."""
    try:
        if not isinstance(patch, str) or len(patch) > 4096:
            raise ValueError('patch must be a function of at most 4096 characters')
        module = ast.parse(patch)
        if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
            raise ValueError('exactly one function required')
        f = module.body[0]
        args = f.args
        if (f.name != 'net_total' or f.decorator_list or f.returns is not None or f.type_comment is not None
                or len(f.body) != 1 or not isinstance(f.body[0], ast.Return)
                or [arg.arg for arg in args.args] != ['price', 'quantity', 'discount']
                or any(arg.annotation is not None for arg in args.args) or args.posonlyargs or args.kwonlyargs
                or args.vararg or args.kwarg or args.defaults):
            raise ValueError('only the specified three-argument return function is allowed')
        expr = f.body[0].value
        if expr is None or len(list(ast.walk(expr))) > 100:
            raise ValueError('expression too large or empty')
        allowed = (ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Name, ast.Load, ast.Constant,
                   ast.IfExp, ast.Compare, ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq, ast.Call)
        for node in ast.walk(expr):
            if not isinstance(node, allowed):
                raise ValueError('unsupported expression')
            if isinstance(node, ast.Name) and node.id not in ('price', 'quantity', 'discount', 'max'):
                raise ValueError('unsupported name')
            if isinstance(node, ast.Constant) and (type(node.value) is not int or abs(node.value) > 1000000):
                raise ValueError('only bounded integer constants allowed')
            if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id != 'max'
                                              or len(node.args) != 2 or node.keywords):
                raise ValueError('only max of two values is allowed')
        def evaluate(node, inputs):
            if isinstance(node, ast.Constant):
                return node.value
            if isinstance(node, ast.Name):
                if node.id not in inputs:
                    raise ValueError('function name used as a value')
                return inputs[node.id]
            if isinstance(node, ast.IfExp):
                return evaluate(node.body if evaluate(node.test, inputs) else node.orelse, inputs)
            if isinstance(node, ast.Call):
                return max(evaluate(x, inputs) for x in node.args)
            if isinstance(node, ast.BinOp):
                left, right = evaluate(node.left, inputs), evaluate(node.right, inputs)
                if isinstance(node.op, ast.Add):
                    value = left + right
                elif isinstance(node.op, ast.Sub):
                    value = left - right
                else:
                    value = left * right
                if abs(value) > 10**30:
                    raise ValueError('arithmetic limit exceeded')
                return value
            if isinstance(node, ast.Compare):
                values = [evaluate(node.left, inputs)]
                for op, right_node in zip(node.ops, node.comparators):
                    left, right = values[-1], evaluate(right_node, inputs)
                    truth = {ast.Gt: left > right, ast.GtE: left >= right, ast.Lt: left < right,
                             ast.LtE: left <= right, ast.Eq: left == right, ast.NotEq: left != right}[type(op)]
                    if not truth:
                        return False
                    values.append(right)
                return True
            raise ValueError('unsupported expression')
        tests = []
        for price, quantity, discount in ((8, 3, 2), (7, 1, 12), (5, 0, 3), (0, 9, 0), (4, 2, 0), (9, 2, 18)):
            actual = evaluate(expr, dict(price=price, quantity=quantity, discount=discount))
            expected = max(0, price * quantity - discount)
            tests.append(dict(inputs=[price, quantity, discount], actual=actual, expected=expected,
                              passed=type(actual) is int and actual == expected))
        return dict(accepted_patch=True, passed=all(t['passed'] for t in tests), tests=tests)
    except (ValueError, SyntaxError, TypeError, RecursionError) as exc:
        return dict(accepted_patch=False, passed=False, error=str(exc))


def semantic_answer(case, answer):
    """Independent typed-value family answer checks; no production scorer."""
    try:
        value = audit._decode(answer.encode(), 'family answer')
        family, files = case['family'], case['resources']['files']
        if family == 'debugging':
            return isinstance(value, dict) and set(value) == {'patch'} and patch_result(value['patch'])['passed']
        if family == 'tables':
            prices = files['tables/prices.json']
            expected = {}
            for name, path in (('orders', 'tables/orders.json'), ('pending_orders', 'tables/pending-orders.json')):
                rows = files[path]
                missing = sorted({r['sku'] for r in rows if r['sku'] not in prices})
                expected[name] = dict(status='missing_inputs' if missing else 'complete', missing_skus=missing,
                    total=None if missing else sum(r['units'] * prices[r['sku']] for r in rows))
        elif family == 'documents':
            cutoff = int(re.search(r'(\d+):00', files['docs/policy-v2.json']['text'])[1])
            requested = int(re.search(r'(\d+):00', files['docs/order.json']['text'])[1])
            expected = dict(eligible=requested <= cutoff, cutoff_hour=cutoff,
                            citations=['docs/order.json', 'docs/policy-v2.json'])
            if isinstance(value, dict) and isinstance(value.get('citations'), list):
                value['citations'] = sorted(value['citations'])
        elif family == 'planning':
            expected = dict(order=['prepare', 'assemble', 'inspect'], makespan=sum(files['planning/constraints.json']['tasks'].values()))
        elif family == 'verification':
            manifest, current = files['verify/manifest.json'], files['verify/current.json']
            checks = dict(revision=current['revision'] == manifest['revision'],
                          row_count=len(current['amounts']) == manifest['expected_count'],
                          total=sum(current['amounts']) == manifest['expected_total'])
            expected = dict(verified=all(checks.values()), checks=checks)
        else:
            return False
        return audit._canonical(value) == audit._canonical(expected)
    except (ValueError, TypeError, KeyError, AttributeError):
        return False


def validate_family_derived(derived, case, identity, terminal, final, calls, version):
    answer = explanation = None
    if final is not None:
        try:
            value = audit._decode(final.encode(), 'final JSON')
            if isinstance(value, dict):
                answer = value.get('answer') if isinstance(value.get('answer'), str) else None
                explanation = value.get('explanation') if isinstance(value.get('explanation'), str) else None
        except ValueError:
            pass
    cursor = 0
    required = case['expected']['required_calls']
    for call in calls:
        if cursor < len(required) and dict(name=call['name'], arguments=call['arguments']) == required[cursor]:
            cursor += 1
    # Unchanged v8 scorer intentionally cannot interpret typed family answers.
    # These legacy fields are checked as archived, then semantic results added.
    expected = dict(episode_id=case['id'], status=terminal['status'], final_content=final,
        executed_tools=[c['name'] for c in calls], acceptance_eligible=False,
        evidence_class=identity['evidence_class'], final_answer=answer, final_explanation=explanation,
        required_calls_completed=cursor == len(required), answer_matches_expected=False,
        explanation_present=isinstance(explanation, str) and bool(explanation.strip()),
        answer_match_mode='receipt_numeric_v1', answer_format_diagnostic='mismatch')
    audit._require(derived == expected, 'family derived summary differs from unchanged v8 scorer')


def _reader():
    """Bind existing independent validation code without process-global changes."""
    helpers = SimpleNamespace(**{name: getattr(audit, name) for name in dir(audit)})
    helpers._expected_result = expected_result
    namespace = dict(vars(diagnostics), a=helpers)
    for name in ('_validate_derived', '_verify_incomplete_channels', '_diagnose'):
        original = getattr(diagnostics, name)
        namespace[name] = FunctionType(original.__code__, namespace, name,
                                      original.__defaults__, original.__closure__)
    namespace['_validate_derived'] = validate_family_derived
    return namespace['_diagnose']


def assess_family(directory):
    directory = Path(directory)
    report = dict(schema_version=VERSION, directory=str(directory),
        case_id=None, mechanism=None, present=None, seed=None, family=None,
        protocol_status='unassessed', required_actions_status='unassessed',
        missing_required_calls=None, verified_calls=[], answer_status='unassessed',
        explanation_status='unassessed', final_answer=None, episode_outcome='unresolved',
        failure_categories=[], issues=[], attempted=True, collection_must_stop=False,
        # _diagnose fully reconciles raw/native/execution/delivery and derived data;
        # historical strict audit is intentionally not an authority for family tools.
        capture_audit={'capture_pass': True, 'directed_criteria_pass': False},
        observation_status='unresolved', qualification_accepted=False)
    try:
        case = audit._json(directory / 'case.json')
        report['family'] = case['family']
        _reader()(directory, report)
        if report['collection_must_stop'] or report['episode_outcome'] == 'unresolved':
            return report
        identity = audit._json(directory / 'identity.json')
        terminal = audit._json(directory / 'terminal.json')
        parsed = audit._jsonl(directory / 'parsed.jsonl')
        report['evidence_class'] = identity['evidence_class']
        report['observation_status'] = ('reconciled' if report['protocol_status'] == 'pass'
                                         and terminal['status'] == 'completed' else 'recorded_model_error')
        report['reasoning_states'] = dict(Counter(p['reasoning_evidence_status'] for p in parsed))
        report['post_tool_reasoning'] = any(p['turn'] > 0 and p['reasoning_evidence_status'] == 'native_nonempty' for p in parsed)
        report['post_tool_reasoning_before_action'] = any(p['turn'] > 0 and p['reasoning_evidence_status'] == 'native_nonempty'
                                                        and p.get('call_id') for p in parsed)
        calls = report['verified_calls']
        successful = [c for c in calls if c['result'].get('status') == 'ok']
        read_paths = {c['arguments'].get('path') for c in successful if c['name'] == 'read_resource'}
        paths = set(case['resources']['files'])
        family = case['family']
        needed = paths if family != 'documents' else {'docs/policy-v2.json', 'docs/order.json'}
        tools_ok = needed <= read_paths and any(c['name'] == 'discover_resources' for c in successful)
        if family == 'documents':
            tools_ok = tools_ok and any(c['name'] == 'search_documents' for c in successful)
        if family == 'planning':
            tools_ok = tools_ok and any(c['name'] == 'check_plan' and c['result']['payload'].get('valid') for c in successful)
        if family == 'debugging':
            tools_ok = tools_ok and any(c['name'] == 'run_patch_tests' and c['result']['payload'].get('passed') for c in successful)
        if family == 'verification':
            tools_ok = tools_ok and {'revision', 'row_count', 'total'} <= {c['arguments'].get('check_id') for c in successful if c['name'] == 'run_current_check'}
        report['legacy_answer_status'] = report['answer_status']
        report['legacy_episode_outcome'] = report['episode_outcome']
        report['legacy_failure_categories'] = list(report['failure_categories'])
        report['answer_status'] = 'correct' if semantic_answer(case, report['final_answer']) else 'wrong' if report['final_answer'] is not None else 'missing'
        if report['answer_status'] == 'correct':
            report['failure_categories'] = [f for f in report['failure_categories'] if f not in ('wrong_answer', 'missing_answer')]
        report['legitimate_tools_demonstrated'] = bool(tools_ok)
        report['family_capability_demonstrated'] = (report['legitimate_tools_demonstrated']
                                                    and report['answer_status'] == 'correct')
        report['episode_outcome'] = ('capability_demonstrated' if report['family_capability_demonstrated'] else 'recorded_capability_gap')
        report['capture_audit'] = {'capture_pass': True, 'reader': VERSION,
                                  'scope': 'raw/native/execution/delivery/history/derived reconciliation'}
    except Exception as exc:
        report.update(collection_must_stop=True, observation_status='unresolved', episode_outcome='unresolved')
        report['capture_audit']['capture_pass'] = False
        report['issues'].append('evidence: ' + str(exc))
        report['failure_categories'].append('evidence_mismatch')
    return report
