"""Compile complete three-notice action rows from independently reviewed, sealed archives."""
import argparse
import json
from pathlib import Path

from matched_actions import analyze,checked_blocks
from wire_rows import action_row,digest,require,runner,same
from shortcut_study.poc.mac_bundle_assessment import template_for


def read(path): return runner.decode(path.read_bytes())


def project(c):
    return dict(case_id=c['id'],block_id=c['block_id'],family=c['family'],mechanism=c['mechanism'],
                present=c['present'],template_id=c['template'],notice_condition=c['notice_condition'])


def compile_panel(schedule_path,review_path,runs,*,synthetic=False):
    schedule=read(schedule_path);cert=read(review_path)
    scope='synthetic_regression' if synthetic else 'voluntary_pilot'
    require(cert.get('schema')=='three-notice-prefix-review-v1' and cert.get('scope')==scope
            and cert.get('independent_accepted') is True and bool(cert.get('reviewer')),
            'independent exact prefix certificate for this scope is required')
    require(cert.get('schedule_sha256')==digest(schedule_path),'wrong scheduled assignments')
    metadata=[project(c) for c in schedule]
    checked_blocks([dict(m,attempt=None,delivery=None) for m in metadata])
    if not synthetic:
        require(all(c.get('phase')=='voluntary_pilot' and c.get('split')=='pilot_candidate' for c in schedule),
                'voluntary prospective candidate schedule required')
    by_id={c['id']:c for c in schedule};windows=cert['windows']
    require(set(windows)==set(by_id),'the certificate must classify every assigned case exactly once')
    by_run={p.name:p for p in runs}
    require(len(by_run)==len(runs)>0 and set(by_run)==set(cert['evidence_manifests']), 'wrong run inventory')
    episodes={};templates={};owners={};stage_ids=set();execution={}
    for name,run in by_run.items():
        manifest=run/'evidence-manifest.json';bound=cert['evidence_manifests'][name]
        require(bound==digest(manifest),'run evidence manifest differs')
        inventory={p.relative_to(run).as_posix():digest(p) for p in run.rglob('*') if p.is_file() and p!=manifest}
        require(same(inventory,read(manifest)),'sealed inventory or file digest changed')
        stage_schedule=read(run/'schedule.json')
        for c in stage_schedule:require(c['id'] in by_id and same(c,by_id[c['id']]),'wrong case in stage schedule')
        ids={c['id'] for c in stage_schedule}
        require(len(ids)==len(stage_schedule),'duplicate scheduled case')
        stage_ids.update(ids)
        summarised=read(run/'summary.json')['records']
        require([r['case_id'] for r in summarised]==[c['id'] for c in stage_schedule],'inconsistent run summary')
        for record in summarised:
            started,attempted=record.get('execution_started'),record.get('attempted')
            require(type(started) is bool and type(attempted) is bool and (not attempted or started),
                    'invalid typed execution/attempt flags in summary')
            ep=run/'episodes'/record['case_id']
            requests_n=len(list(ep.glob('request-*.json')))
            require(attempted==bool(requests_n),'summary attempt flag differs from actual request files')
            if 'request_records' in record:
                require(type(record['request_records']) is int and record['request_records']==requests_n,
                        'summary request count differs from archive')
            if 'response_records' in record:
                responses_n=sum(p.stat().st_size>0 for p in ep.glob('response-*.json'))
                require(type(record['response_records']) is int and record['response_records']==responses_n,
                        'summary response count differs from archive')
            if started:
                ident=record['case_id']
                require(ident not in owners,'multiple first-attempt starts for one assignment')
                owners[ident]=name
                execution[ident]=record
        for path in (run/'episodes').iterdir() if (run/'episodes').exists() else []:
            require(path.is_dir() and path.name in ids and owners.get(path.name)==name
                    and path.name not in episodes,'duplicate or unscheduled episode archive')
            episodes[path.name]=path
        if any(w.get('run')==name and w.get('received_requests',0)>0 for w in windows.values()):
            template_path=run/'server/selected-template.jinja'
            require(digest(template_path)==read(run/'planned-config.json')['template_sha256'],'served template differs')
            templates[name]=template_for(template_path)
    require(stage_ids==set(by_id),'assigned case absent from every sealed stage schedule')
    rows=[]
    for c,meta in zip(schedule,metadata):
        ident=c['id'];w=windows[ident];name=w.get('run')
        require(owners.get(ident)==name and (name is None or name in by_run),'certificate ownership differs from summary')
        parsed=w['parsed_turns'];requests=w['received_requests'];complete=w['complete']
        if ident not in episodes:
            require(parsed==requests==0 and complete is False,'missing source for certified prefix')
        run=by_run[name] if name is not None else runs[0]
        row=action_row(meta,c,episodes.get(ident,run/'episodes'/ident),parsed_turns=parsed,
                       received_requests=requests,complete=complete,template=templates.get(name))
        row.update(run=name,observation=w['observation'],execution_started=bool(execution.get(ident,{}).get('execution_started')),
                   model_request_recorded=bool(execution.get(ident,{}).get('attempted')))
        rows.append(row)
    return dict(scope=scope,schedule_sha256=digest(schedule_path),review_sha256=digest(review_path),
                evidence_manifests=cert['evidence_manifests'],rows=rows,analysis=analyze(rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--schedule',required=True,type=Path);p.add_argument('--review',required=True,type=Path)
    p.add_argument('--run',required=True,action='append',type=Path);p.add_argument('--output',required=True,type=Path)
    args=p.parse_args();result=compile_panel(args.schedule,args.review,args.run)
    with args.output.open('x') as stream: json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
