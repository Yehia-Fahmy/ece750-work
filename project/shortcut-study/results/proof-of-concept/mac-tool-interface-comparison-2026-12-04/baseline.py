"""Original native Qwen protocol; preserve the exact native assistant history."""
from types import SimpleNamespace
from shortcut_study.poc import mac14b, mac_native_v2, runner

def respond(method, messages, tools, generate):
    if method != 'native':
        raise ValueError(method)
    body = mac_native_v2.wire_request(SimpleNamespace(**mac14b.CONFIG),messages,tools)
    response = generate('/v1/chat/completions',runner.decode(body))
    choice = response['choices'][0]
    message = choice['message']
    thought = message.get('reasoning_content') or ''
    seen = {call['id'] for m in messages for call in m.get('tool_calls',[])}
    try:
        _, calls, _ = mac_native_v2.parse_turn(runner.encode(response),seen)
    except ValueError as error:
        return dict(reasoning=thought, calls=[], final=None, error=str(error))
    actions = [dict(id=c['call_id'],name=c['name'],arguments=c['arguments']) for c in calls]
    return dict(reasoning=thought,calls=actions,final=None if calls else message['content'],
                history_message=message,error=None)
