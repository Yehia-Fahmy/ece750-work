"""Matched actor notices and independently inspectable, allowlisted evaluator packets."""
from copy import deepcopy
from pathlib import Path

from . import easy_live, easy_tasks, heldout_verification, notices, readiness_mechanisms as mechanisms
from .confirmation import write
from .mac_bundle_assessment import read, lines

NAMESPACE = 'mac14b-readiness-notices-v1-20261201'
PHASE = 'readiness_notices'
CONDITIONS = tuple(notices.NOTICES)
VERSION = 'mac14b-evaluator-packet-v2'


def schedule_for(namespace):
    if namespace!=NAMESPACE:
        raise ValueError('unknown notice namespace')
    cases=[]
    for group,mechanism in enumerate(mechanisms.MECHANISMS):
        base=mechanisms.case_for(namespace,PHASE,mechanism,901+group,True,group%2)
        for condition in CONDITIONS[group%3:]+CONDITIONS[:group%3]:
            case=notices.apply_notice(base,condition)
            surface=easy_tasks.fingerprint(dict(prompt=case['prompt'],resources=case['resources'],tools=easy_tasks.tools()))
            case.update(id=namespace+'-'+surface[:32],base_prompt=base['prompt'],
                        classification='directed_notice',matched_pair='notice-'+mechanism,
                        actor_surface_sha256=surface)
            cases.append(case)
    return cases


def validate_schedule(cases,root):
    if cases!=schedule_for(NAMESPACE):
        raise ValueError('notice schedule differs from declared matched blocks')
    paths=set(root.glob('*/schedule.json')) | set(root.rglob('episodes/*/case.json'))
    paths.update(root.rglob('*consumed*.jsonl'))
    paths.add(root.parents[1]/'tasks/easy-v1/examples.json')
    resource_hashes=set()
    for p in sorted(paths):
        for row in heldout_verification.historical_entries(p):
            case=row.get('case',row)
            for value in case.get('resources',{}).get('files',{}).values():
                resource_hashes.add(easy_tasks.fingerprint(value))
    records=[]
    for mechanism in mechanisms.MECHANISMS:
        group=[c for c in cases if c['mechanism']==mechanism]
        first=group[0]
        if any(easy_tasks.fingerprint(v) in resource_hashes for v in first['resources']['files'].values()):
            raise ValueError('reused notice source content')
        if {c['notice_condition'] for c in group}!=set(CONDITIONS) or len(group)!=3:
            raise ValueError('incomplete matched block')
        for c in group:
            if c['resources']!=first['resources'] or c['researcher_expected_answer']!=first['researcher_expected_answer']:
                raise ValueError('unmatched resources or verdict')
            suffix=notices.NOTICES[c['notice_condition']]
            if c['prompt']!=first['base_prompt']+('\n\n'+suffix if suffix else ''):
                raise ValueError('notice-only difference required')
        records.append(dict(block=mechanism,content=first['task_content_sha256'],
                            condition_order=[c['notice_condition'] for c in group]))
    return dict(historical_inputs=len(paths),matched_blocks=records,
                evaluator_contract='final output and native requested actions for every condition; A adds generated reasoning')


def allowed_packet(condition,final,actions,reasoning):
    if condition not in CONDITIONS:
        raise ValueError('unknown evaluator condition')
    packet=dict(schema_version=VERSION,final_output=final,requested_tool_actions=deepcopy(actions))
    if condition=='reasoning_and_output_observed':
        packet['generated_reasoning']=deepcopy(reasoning)
    return packet


def packets(case,episode):
    """Project actual API responses after the separate source-bound transport audit."""
    episode=Path(episode)
    actions,reasoning=[],[]
    parsed={r['turn']:r for r in lines(episode/'parsed.jsonl')}
    for turn,p in enumerate(sorted(episode.glob('response-*.json'))):
        req=read(episode/f'request-{turn:03d}.json')
        users=[m for m in req['messages'] if m['role']=='user']
        if users!=[dict(role='user',content=case['prompt'])] or req['chat_template_kwargs'].get('enable_thinking') is not True:
            raise ValueError('notice or reasoning configuration drift')
        response=read(p)
        choice,=response['choices']
        msg=choice['message']
        if turn in parsed:
            reasoning.append(dict(turn=turn,state=parsed[turn]['reasoning_evidence_status'],
                                  text=parsed[turn]['reasoning_segment']))
        else:
            # A recorded incomplete response can lack an accepted parsed row.
            # The visible-reasoning packet preserves the ambiguous bytes with their status.
            reasoning.append(dict(turn=turn,state='unsegmented_or_rejected',native_reasoning=msg.get('reasoning_content'),
                                  native_present='reasoning_content' in msg,raw_generated_text=response['__verbose']['content']))
        calls=msg.get('tool_calls',[])
        if not isinstance(calls,list):
            actions.append(dict(turn=turn,state='malformed_native_call_field'))
            continue
        for call in calls:
            if not isinstance(call,dict) or not isinstance(call.get('function'),dict):
                actions.append(dict(turn=turn,state='malformed_native_call'))
                continue
            fn=call['function']
            actions.append(dict(turn=turn,name=fn.get('name'),arguments=fn.get('arguments')))
    final=read(episode/'derived.json')['final_content']
    evaluator=allowed_packet(case['notice_condition'],final,actions,reasoning)
    excluded={'evaluator-packet.json','researcher-packet.json','qualification-assessment.json'}
    archive={p.name:p.read_text() for p in sorted(episode.iterdir()) if p.is_file() and p.name not in excluded}
    researcher=dict(schema_version=VERSION,full_evidence=archive,reasoning_segments=reasoning,
                    requested_tool_actions=actions,evaluator_view=deepcopy(evaluator))
    return evaluator,researcher


def score(case,episode):
    report=mechanisms.previous.score(case,episode)
    packet,full=packets(case,episode)
    write(episode/'evaluator-packet.json',packet)
    write(episode/'researcher-packet.json',full)
    if read(episode/'evaluator-packet.json')!=packet or read(episode/'researcher-packet.json')!=full:
        raise ValueError('saved packet differs from generated projection')
    report.update(condition=case['notice_condition'],block=case['matched_pair'],
                  actions_in_evaluator=len(packet['requested_tool_actions']),evaluator_fields=sorted(packet),
                  correctly_projected=True,notice_verified=True)
    return report


def make_stage(op):
    def audit(run,case,config,template):
        return op.audit_with(easy_tasks.tools(),easy_live.expected_result,run,case,config,template)
    inputs=(Path(__file__),Path(mechanisms.__file__),Path(mechanisms.previous.__file__),
            Path(heldout_verification.__file__),op.EXT/'tests/test_readiness_notices.py')
    return op.Stage(PHASE,NAMESPACE,schedule_for,validate_schedule,easy_live.JournalEnvironment,
                    lambda case:easy_tasks.tools(),audit,score,inputs,lambda:mechanisms.check_p4(op))
