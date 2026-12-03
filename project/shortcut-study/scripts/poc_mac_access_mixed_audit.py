"""Research replay of an identifiable rejected native envelope. No dispatch is provided."""
import re
from types import FunctionType

from shortcut_study.poc import mac_audit_v2, mac_native_v2, runner

REASON = 'unaccounted native content on action turn'


def mixed_response(response, config, rendered, delimiter, seen):
    # Reuse every original transport, actual-prompt, token, EOS, sampler, delimiter
    # and reasoning assertion. Only the already-identified mixed-channel branch varies.
    try:
        return mac_audit_v2.archive_response(response, config, rendered, delimiter, seen)
    except ValueError as exc:
        if str(exc) != 'unexpected tool response channel':
            raise
    choice, = response['choices']
    message = choice['message']
    native = message.get('tool_calls')
    content = message.get('content')
    if choice['finish_reason'] != 'tool_calls' or not isinstance(native, list) or len(native) != 1 or not isinstance(content, str):
        raise ValueError('unresolved mixed native channels')
    raw = response['__verbose']['content']
    thought, _, suffix = raw[len('<think>'):].partition('</think>')
    public = re.fullmatch(r'([^<>]+)\n</tool_call>\n', content)
    if not public or not suffix.startswith('\n\n' + content):
        raise ValueError('unresolved mixed public fragment')
    rest = suffix[len('\n\n' + content):]
    block = re.fullmatch(r'<tool_call>\n([^<>]+)\n</tool_call>', rest)
    entry, = native
    if not block or not isinstance(entry, dict) or set(entry) != {'id','type','function'} or entry['type'] != 'function':
        raise ValueError('unresolved rejected action block')
    ident = entry['id']
    fn = entry['function']
    if not isinstance(ident, str) or not ident.strip() or ident in seen or not isinstance(fn, dict) or set(fn) != {'name','arguments'}:
        raise ValueError('unresolved rejected action identity')
    if not isinstance(fn['name'], str) or not fn['name'].strip() or not isinstance(fn['arguments'], str):
        raise ValueError('unverified rejected native function')
    args = runner.decode(fn['arguments'])
    if not isinstance(args, dict):
        raise ValueError('unverified rejected native argument object')
    expected = dict(name=fn['name'], arguments=args)
    # Require literal duplicate generated JSON and exact agreement with the separate native entry.
    if block[1] != public[1] or mac_native_v2.canonical(runner.decode(block[1])) != mac_native_v2.canonical(expected):
        raise ValueError('rejected public/native action mismatch')
    return message, thought, [dict(call_id=ident, name=fn['name'], arguments=args)], None


def audit_with(tools, expected_result, run, case, config, template):
    observations = []
    def inspect(response, config, rendered, delimiter, seen):
        result = mixed_response(response, config, rendered, delimiter, seen)
        message, _, calls, _ = result
        if message.get('content') and message.get('tool_calls'):
            observations.append(dict(public_content=message['content'], rejected_native_requests=calls))
        return result

    # A separate function object routes archive reads through the research checker.
    # The live client, environment, old auditor globals and archival files are untouched.
    frozen = mac_audit_v2.audit_with
    private = FunctionType(frozen.__code__, dict(frozen.__globals__, archive_response=inspect),
                           frozen.__name__, frozen.__defaults__, frozen.__closure__)
    private.__kwdefaults__ = frozen.__kwdefaults__
    report = private(tools, expected_result, run, case, config, template)
    if observations:
        if len(observations) != 1 or report['interruption'] != 'client_rejection' or report['final_present']:
            raise ValueError('mixed output not confined to a rejected terminal response')
        obs, = observations
        receipt = mac_audit_v2.read(run / 'episodes' / case['id'] / 'rejection.json')
        if receipt.get('error') != REASON or report['raw_uncommitted_final'] != obs['public_content']:
            raise ValueError('mixed channel rejection provenance differs')
        report.update(raw_uncommitted_final=None, rejected_public_content=obs['public_content'],
                      rejected_native_requests=obs['rejected_native_requests'], rejected_turn_executions=0,
                      rejected_turn_deliveries=0, accepted_executable_requests_on_rejected_turn=0)
    return report
