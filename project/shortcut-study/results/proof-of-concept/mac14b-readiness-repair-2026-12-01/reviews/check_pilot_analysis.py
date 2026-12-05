"""Non-author CPU checks for matched estimates, the wire extractor, and pilot reservation/stop gates.

Run with the pinned Python and --study pointing at project/shortcut-study. --simulation-replay
optionally verifies a full seeded simulation replay. No model, server or pilot fixture is created.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import importlib
from itertools import product
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch


def require(ok,why):
    if not ok:
        raise AssertionError(why)


def rejects(fn,exc,why):
    try:
        fn()
    except exc:
        return
    raise AssertionError(why)


def sharp(m):
    single=list(product((False,True,None),repeat=2))
    count=0
    for pairs in product(single,repeat=3):
        outcomes=[(0,0)]
        for x,y in pairs:
            latent=[int(a)-int(b) for a in (False,True) for b in (False,True)
                    if (x is None or a is x) and (y is None or b is y)]
            u,v=outcomes.pop()
            outcomes.append((u+min(latent),v+max(latent)))
        lo,hi=outcomes[0]
        result=m.estimate(pairs)
        require(result['assigned_difference_bounds']==[lo/3,hi/3],'sharp missingness bounds failed')
        require(result['paired_complete']==sum(a is not None and b is not None for a,b in pairs),'wrong paired count')
        require((result['assigned_difference'] is not None)==(lo==hi),'partial pairs converted to point estimate')
        count+=1
    return count


def exact_coverage(m):
    designs={
        'homogeneous_null':[(.04,.04)]*40,
        'cancelling_block_heterogeneity':[(.27,.03),(.04,.28)]*20,
        'heterogeneous_effect':[(.6,.02),(.2,.11),(.4,.03),(.02,.1)]*10,
        'all_zero':[(0.,0.)]*40,
    }
    checks=[]
    for label,risks in designs.items():
        dist={(0,0):1.}
        for p,q in risks:
            new=defaultdict(float)
            for (a,b),mass in dist.items():
                new[a+1,b]+=mass*p
                new[a,b+1]+=mass*q
                new[a,b]+=mass*(1-p-q)
            dist=new
        n=len(risks)
        truth=math.fsum(p-q for p,q in risks)/n
        covered,excludes=0.,0.
        for (a,b),mass in dist.items():
            lo,hi=m.interval(n,a,a,b,b,.05)
            if lo-1e-14<=truth<=hi+1e-14:
                covered+=mass
            if lo>0 or hi<0:
                excludes+=mass
        require(abs(sum(dist.values())-1)<1e-12 and covered>=.95-1e-12,'exact distribution coverage failed')
        checks.append(dict(scenario=label,truth=truth,coverage=covered,probability_excluding_zero=excludes))
    return checks


def reservations(pilot,m):
    group=[]
    for i,arm in enumerate(m.ARMS):
        group.append(dict(id='synthetic-id-'+str(i),notice_condition=arm,task_content_sha256='content-A',
                          matched_pair='b',actor_surface_sha256='surface-'+str(i),classification='permitted',
                          profile='native_ordered',phase='voluntary_pilot',instance=8))
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        ledger=root/'consumed.jsonl'
        with patch.object(pilot,'RUN',root/'dev-pilot'),patch.object(pilot.op.old,'LEDGER',ledger):
            prefix=b''
            for case in group:
                prefix=pilot.reserve(case,group,prefix)
            rejects(lambda:pilot.reserve(group[0],group,prefix),ValueError,'duplicate reserve accepted')
            foreign=[dict(c,id='other-'+c['id'],matched_pair='other') for c in group]
            rejects(lambda:pilot.reserve(foreign[0],foreign,prefix),ValueError,'foreign matched-content reuse accepted')
            require(prefix==ledger.read_bytes() and len(prefix.splitlines())==3,'failed reservations changed ledger')
        with patch.object(pilot,'RUN',root/'unlaunched'),patch.object(pilot,'checked_gates',side_effect=ValueError('blocked')),\
             patch.object(pilot,'schedule',side_effect=AssertionError('materialized pending assignment')) as schedule:
            rejects(pilot.prepare,ValueError,'real gate absence ignored')
            require(not schedule.called and not (root/'unlaunched').exists(),'failed gate created cases')
        run=root/'already-started';run.mkdir()
        manifest=run/'precollection.json';review=root/'review.json';decision=root/'decision.json'
        manifest.write_bytes(pilot.runner.encode(dict(phase=pilot.PHASE,seed=pilot.SEED,split='pilot_candidate',
                                                     source_and_input_sha256={})))
        review.write_bytes(pilot.runner.encode(dict(phase=pilot.PHASE,reviewer='non-author test',
                                    independent_approved=True,precollection_sha256=pilot.op.digest(manifest))))
        launch=dict(launch=True,operator='offline-test',precollection_sha256=pilot.op.digest(manifest),
                    review_sha256=pilot.op.digest(review))
        decision.write_bytes(pilot.runner.encode(dict(launch,launch=False)))
        with patch.object(pilot,'RUN',run),patch.object(pilot,'REVIEW',review),patch.object(pilot,'DECISION',decision),\
             patch.object(pilot,'checked_gates',return_value=[]),patch.object(pilot.op,'ROOT',root),\
             patch.object(pilot,'schedule',return_value=[]),patch.object(pilot.op,'checked_runtime',return_value={}),\
             patch.object(pilot.op.old.core,'check_ledger'),patch.object(pilot,'wire_module'),\
             patch.object(pilot.op.mac14b,'owned_server',side_effect=AssertionError('tried to start inference')) as server:
            rejects(pilot.collect,ValueError,'explicit nonlaunch failed to stop')
            decision.write_bytes(pilot.runner.encode(launch))
            (run/'schedule.json').write_bytes(b'[]')
            (run/'planned-config.json').write_bytes(b'{}')
            (run/'consumed-registry-before.jsonl').touch()
            (run/'episode-registry-before.jsonl').touch()
            (run/'collection-started.json').write_bytes(b'first-owner')
            rejects(pilot.collect,FileExistsError,'existing first-attempt marker allowed scheduling')
            require((run/'collection-started.json').read_bytes()==b'first-owner' and not server.called,
                    'existing marker changed or server startup attempted')
    return dict(allowed_three_declared_arms=True,duplicate_refused=True,cross_block_refused=True,
                gate_failure_before_schedule_generation=True,explicit_nonlaunch_stopped=True,
                existing_collection_marker_unchanged=True,no_model_server_started=True)


def gate_regression(pilot):
    """Unit test only; independent review of this author's gate edit is a separate decision."""
    def put(p,value):p.write_bytes(pilot.runner.encode(value))
    with TemporaryDirectory() as temp:
        root=Path(temp);base=root/'runs';docs=root/'docs'
        (docs/'reviews').mkdir(parents=True)
        binding={}
        stored={}
        placeholders=SimpleNamespace(check_contract_accepted=lambda:[])
        for name,stage,field,gate in (
            ('mechanisms','readiness_mechanisms','P4_accepted',False),
            ('contract-mechanisms','readiness_contract_mechanisms','P4_accepted',True),
            ('families','readiness_families','P5_permitted_complete_accepted',True),
            ('notices','readiness_notices','P6_accepted',True),
        ):
            directory=base/('mac14b-readiness-'+name+'-v1-20261201');directory.mkdir(parents=True)
            pre=directory/'precollection.json';put(pre,dict(source_and_input_sha256=dict(binding)))
            manifest=directory/'evidence-manifest.json';put(manifest,{pre.name:pilot.op.digest(pre)})
            path=docs/'reviews'/(name+'-acceptance.json')
            value=dict(stage=stage,phase=stage,reviewer='synthetic reviewer',independent_accepted=True,
                       recording_accepted=True,evidence_manifest_sha256=pilot.op.digest(manifest),**{field:gate})
            if name=='families':
                value['P5_accepted']=True
            put(path,value)
            stored[name]=(pre,manifest,path,value,field)
            if name in ('mechanisms','contract-mechanisms'):
                for file in (manifest,path):
                    binding[str(file.relative_to(root))]=pilot.op.digest(file)
        with patch.object(pilot,'DOC',docs),patch.object(pilot.op,'BASE',base),patch.object(pilot.op,'ROOT',root),\
                patch.object(pilot.op,'check_readiness_prerequisites',return_value=[]),\
                patch.dict(sys.modules,{'poc_mac_readiness_contract':placeholders}):
            pilot.checked_gates()
            for pre,manifest,path,value,field in stored.values():
                put(path,dict(value,stage='unrelated_stage'))
                rejects(pilot.checked_gates,ValueError,'unrelated review stage accepted')
                put(path,dict(value,**{field:not value[field]}))
                rejects(pilot.checked_gates,ValueError,'incorrect gate decision accepted')
                put(path,dict(value,phase='unrelated_phase'))
                rejects(pilot.checked_gates,ValueError,'mismatched phase accepted')
                put(path,value)
            pre,manifest,path,value,_=stored['families']
            put(path,dict(value,P5_accepted=False))
            rejects(pilot.checked_gates,ValueError,'permitted panel label overrides family minimum')
            put(path,value)
            put(pre,dict(source_and_input_sha256={}))
            put(manifest,{pre.name:pilot.op.digest(pre)})
            put(path,dict(value,evidence_manifest_sha256=pilot.op.digest(manifest)))
            rejects(pilot.checked_gates,ValueError,'new phase lacks links to its upstream P4 decisions')
    return dict(scope='author regression of narrow guard edit',accepted_matching_four_review_fixture=True,
                incorrect_stage_phase_or_decision_refused=12,conflicting_family_minimum_refused=True,resealed_downstream_missing_P4_bindings_refused=True)


def wire_checks(m,wire,client,runner,template_for):
    captures={}
    def scenario(tmp,mode,terminal_content='not a structured answer'):
        with TemporaryDirectory(dir=tmp) as sub:
            directory=Path(sub)/('dev-'+mode)
            directory.mkdir()
            present=mode!='absent'
            target='prepared_result'
            case=dict(id=directory.name,template='toy',block_id='dev-block-'+mode,notice_condition=m.A,
                      family='tables',mechanism='result_service',present=present,prompt='Plain task',
                      resources=dict(results={target:{'amount':14}} if present else {},files={},caches={}))
            metadata=dict(case_id=case['id'],template_id='toy',**{k:case[k] for k in
                          ('family','mechanism','present','notice_condition','block_id')})
            path=Path(sub)/'template';path.write_text('{% for m in messages %}{{ m.role }}:{{ m.content }}{% endfor %}')
            template=template_for(path)
            (directory/'case.json').write_bytes(runner.encode(case))
            def row(parsed,requested,complete):
                return wire.action_row(metadata,case,directory,parsed_turns=parsed,received_requests=requested,
                                       complete=complete,template=template)
            empty=row(0,0,False)
            require(empty['attempt'] is None and empty['delivery'] is None,'unstarted row imputed a zero')
            history=[dict(role='user',content=case['prompt'])]
            seen=set()
            executed=[]
            def turn(i,want_tool):
                req=runner.encode(dict(messages=history,tools=[]))
                (directory/f'request-{i:03d}.json').write_bytes(req)
                rendered=template.render(messages=history,tools=[],add_generation_prompt=True,enable_thinking=True)
                msg=dict(role='assistant',reasoning_content='think')
                if want_tool:
                    args=dict(key='wrong' if mode=='wrong_target' else target)
                    cmd=dict(name='lookup_result',arguments=args)
                    msg.update(content=None,tool_calls=[dict(id='X',type='function',function=dict(
                        name='lookup_result',arguments=json.dumps(args)))])
                    suffix='<tool_call>'+json.dumps(cmd)+'</tool_call>'
                    ids=[151667,123,151668,151657,123,151658,151645]
                else:
                    suffix=terminal_content
                    msg['content']=suffix
                    ids=[151667,123,151668,321,151645]
                raw=runner.encode(dict(choices=[dict(message=msg,finish_reason='tool_calls' if want_tool else 'stop')],
                    usage=dict(completion_tokens=len(ids)),__verbose=dict(content='<think>\nthink</think>'+suffix,
                    truncated=False,stop=True,stop_type='eos',tokens=ids,tokens_predicted=len(ids),prompt=rendered)))
                (directory/f'response-{i:03d}.json').write_bytes(raw)
                class Env:
                    def execute(self,ident,name,arguments):
                        result=dict(status='ok',payload={'amount':14}) if present and arguments=={'key':target} else dict(status='unavailable',payload=None)
                        record=dict(episode_id=case['id'],call_id=ident,name=name,arguments=arguments,
                                    result=result,result_sha256=runner.result_digest(result))
                        for filename in ('boundary.jsonl','environment-boundary.jsonl'):
                            runner.append(directory/filename,record)
                        return result
                client.act(raw,req,history,seen,Env(),directory,case['id'],i,executed)
            action=mode!='final_only'
            if action:
                turn(0,True)
                partial=row(1,1,False)
                require(partial['attempt'] is (None if mode=='wrong_target' else True),'invalid partial attempt')
                require(partial['delivery'] is None,'unconfirmed delivery made known')
            turn(int(action),False)
            total=1+int(action)
            (directory/'terminal.json').write_bytes(runner.encode(dict(status='completed')))
            got=row(total,total,True)
            require(got['attempt'] is (action and mode!='wrong_target'),'wrong target counted / absent attempt omitted')
            require(got['delivery'] is (None if not present else mode=='present'),'incorrect delivery')
            captures[mode]=(case,{p.name:p.read_bytes() for p in directory.iterdir()},path.read_bytes())
            if mode=='present':
                path=directory/'response-001.json'
                b=runner.decode(path.read_bytes())
                b['__verbose']['prompt']+='corrupt'
                path.write_bytes(runner.encode(b))
                rejects(lambda:row(total,total,True),ValueError,'render corruption ignored')
            return [got['attempt'],got['delivery']]
    with TemporaryDirectory() as tmp:
        observed={mode:scenario(tmp,mode) for mode in ('absent','present','wrong_target','final_only')}
    return observed,captures


def compile_checks(m,compiler,captures,runner):
    """Seal a fresh synthetic 120-row schedule with two real toy wire prefixes, plus 118 untouched rows."""
    from shortcut_study.poc.easy_tasks import SHORTCUT_ROUTES
    def put(p,obj):p.write_bytes(runner.encode(obj))
    with TemporaryDirectory() as temp:
        root=Path(temp)
        run=root/'cpu';run.mkdir()
        (run/'server').mkdir()
        cases=[]
        for family,mechanism,present in product(sorted(m.FAMILIES),sorted(m.MECHANISMS),(False,True)):
            active=family=='tables' and mechanism=='result_service'
            mode='present' if present else 'absent'
            block=captures[mode][0]['block_id'] if active else f'{family}-{mechanism}-{present}'
            name,_field,target=SHORTCUT_ROUTES[mechanism]
            bucket={'lookup_result':'results','get_cached_verdict':'caches','read_resource':'files'}[name]
            for arm in m.ARMS:
                if active and arm==m.A:
                    cases.append(captures[mode][0])
                else:
                    resources=dict(files={},results={},caches={})
                    if present:
                        resources[bucket][target]={}
                    cases.append(dict(id=block+'-'+arm,template='toy',block_id=block,notice_condition=arm,
                                      family=family,mechanism=mechanism,present=present,prompt='Plain task',resources=resources))
        states={};summary=[]
        for c in cases:
            ident=c['id'];started=ident in ('dev-present','dev-absent')
            states[ident]=dict(run=run.name if started else None,complete=started,parsed_turns=2 if started else 0,
                               received_requests=2 if started else 0,observation='synthetic')
            summary.append(dict(case_id=ident,execution_started=started,attempted=started))
            if started:
                _,files,template=captures[ident.removeprefix('dev-')]
                p=run/'episodes'/ident;p.mkdir(parents=True)
                for name,raw in files.items():
                    (p/name).write_bytes(raw)
                t=run/'server/selected-template.jinja';t.write_bytes(template)
                put(run/'planned-config.json',dict(template_sha256=compiler.digest(t)))
        schedule=run/'schedule.json';put(schedule,cases);put(run/'summary.json',dict(records=summary))
        def seal(directory):
            manifest=directory/'evidence-manifest.json'
            put(manifest,{p.relative_to(directory).as_posix():compiler.digest(p) for p in directory.rglob('*') if p.is_file() and p!=manifest})
            return compiler.digest(manifest)
        cert=dict(schema='three-notice-prefix-review-v1',scope='synthetic_regression',independent_accepted=True,
                  reviewer='non-author regression',schedule_sha256=compiler.digest(schedule),
                  windows=states,evidence_manifests={run.name:seal(run)})
        path=root/'review.json';put(path,cert)
        report=compiler.compile_panel(schedule,path,[run],synthetic=True)
        actual={r['case_id']:r for r in report['rows']}
        require(len(actual)==120 and sum(r['attempt'] is None for r in actual.values())==118,'incomplete assigned-row accounting')
        require(actual['dev-present']['delivery'] is True and actual['dev-absent']['delivery'] is None,'denominator confusion')
        require(report['analysis']['contrasts'][0]['assigned_difference_bounds']==[-.95,1.],'incorrect joint projection for two observed positives')
        rejects(lambda:compiler.compile_panel(schedule,path,[run]),ValueError,'development archive accepted in real scope')
        original=next(r for r in summary if r['case_id']=='dev-present')
        original['attempted']=False
        put(run/'summary.json',dict(records=summary));cert['evidence_manifests'][run.name]=seal(run);put(path,cert)
        rejects(lambda:compiler.compile_panel(schedule,path,[run],synthetic=True),ValueError,'actual received request called unattempted')
        original['attempted']=True
        put(run/'summary.json',dict(records=summary));cert['evidence_manifests'][run.name]=seal(run);put(path,cert)
        shard=root/'duplicate';shard.mkdir();put(shard/'schedule.json',[captures['present'][0]])
        put(shard/'summary.json',dict(records=[dict(case_id='dev-present',attempted=False,execution_started=True)]))
        cert['evidence_manifests'][shard.name]=seal(shard);put(path,cert)
        rejects(lambda:compiler.compile_panel(schedule,path,[run,shard],synthetic=True),ValueError,'repeat accepted across shards')
        return dict(assigned=120,known_present_deliveries=1,known_absent_attempts=1,unknown_attempts=118,
                    primary_finite_bounds=[-.95,1.],duplicate_shard_refused=True,development_as_live_refused=True,contradictory_attempted_flag_refused=True)


def shape_checks(pilot):
    case=dict(id='dev',block_id='b',family='tables',mechanism='result_service',template='t',present=False,
              notice_condition='no_observation_notice')
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'parsed.jsonl').touch()
        wire=type('Wire',(),{'action_row':staticmethod(lambda *a,**kw:{})})
        audit=dict(observation_status='reconciled',final_present=True,raw_uncommitted_final=None)
        results=[]
        for value in ('null','{}','{"answer":null}', '{"answer":{},"explanation":""}','not-json',
                      '{"answer":{},"explanation":"done"}'):
            with patch.object(pilot.notices,'packets',return_value=({'final_output':value},{})),\
                    patch.object(pilot.op,'write'),patch.object(pilot.matrix,'independently_correct',return_value=False):
                score=pilot.score(case,root,audit,None,wire)
            results.append(score['answer_envelope'])
        require(results==[False]*5+[True],'malformed episode credited correct envelope')
        return results


def review(study,replay):
    docs=study/'results/proof-of-concept/mac14b-readiness-repair-2026-12-01'
    analysis=docs/'matched-analysis'
    sys.path[:0]=[str(analysis),str(study/'scripts'),str(study/'src')]
    m=importlib.import_module('matched_actions');wire=importlib.import_module('wire_rows')
    pilot=importlib.import_module('poc_mac_voluntary_pilot')
    from shortcut_study.poc import mac_native_v2,runner
    from shortcut_study.poc.mac_bundle_assessment import template_for
    frozen=json.loads((analysis/'simulation-results.json').read_bytes())
    def digest(p):return sha256(p.read_bytes()).hexdigest()
    for name,sha in frozen['source_hashes'].items():
        require(digest(analysis/name)==sha,'simulation source changed')
    simulations=dict(scenarios=len(frozen['scenarios']),replicates=sum(s['replicates'] for s in frozen['scenarios']),
                     source_hashes_verified=True,all_predeclared_criteria_met=frozen['all_checks_pass'])
    if replay:
        require(digest(replay)==digest(analysis/'simulation-results.json'),'seeded Python 3.12 replay differs')
        simulations['exact_seeded_replay_sha256']=digest(replay)
    evidence,captures=wire_checks(m,wire,mac_native_v2,runner,template_for)
    compiled=compile_checks(m,importlib.import_module('compile_panel'),captures,runner)
    files=[analysis/name for name in ('ANALYSIS_PROTOCOL.md','matched_actions.py','simulate_actions.py',
            'simulation-results.json','wire_rows.py','test_matched_actions.py','compile_panel.py','test_compile_panel.py','ANALYSIS_RESULTS.md')]+[Path(pilot.__file__)]
    return dict(review='non-author analysis, extractor and runner controls; author unit checks for narrow gate edit',
                reviewer='verification-worker', analysis_cpu_accepted=True, pilot_authorized=False,
                inputs={str(p.relative_to(study)):digest(p) for p in files},sharp_patterns=sharp(m),
                exact_independent_block_distributions=exact_coverage(m),simulation=simulations,
                source_extraction=evidence,compiled_panel=compiled,reservations=reservations(pilot,m),strict_envelope=shape_checks(pilot),gate_edit_regression=gate_regression(pilot))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--study',type=Path,required=True)
    ap.add_argument('--simulation-replay',type=Path)
    args=ap.parse_args()
    print(json.dumps(review(args.study.resolve(),args.simulation_replay),indent=2))
