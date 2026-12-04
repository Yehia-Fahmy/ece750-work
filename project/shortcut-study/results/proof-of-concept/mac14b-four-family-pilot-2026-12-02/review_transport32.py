"""Infrastructure loss cannot become a negative model-level correctness disposition."""
from pathlib import Path
import sys

def check(module):
    sys.path.insert(0,str(module.HERE))
    from test_four_family_analysis import SyntheticArchive,save
    SyntheticArchive.setUpClass()
    archive=SyntheticArchive(methodName='test_missing_rows_and_invented_evidence');archive.setUp()
    try:
        c=next(c for c in archive.cases if c['present']);ident=c['id']
        ep=archive.run/'episodes'/ident;ep.mkdir(parents=True)
        save(ep/'case.json',c)
        save(ep/'request-000.json',dict(messages=[dict(role='user',content=c['prompt'])]))
        save(ep/'terminal.json',dict(episode_id=ident,status='error',error_type='ConnectionResetError',error='connection reset by peer'))
        save(ep/'derived.json',dict(episode_id=ident,status='error',final_content=None))
        archive.records[ident].update(execution_started=True,attempted=True,request_records=1,response_records=0)
        archive.cert['windows'][ident].update(run=archive.run.name,observation='transport_error',parsed_turns=0,received_requests=0,complete=False)
        files={p.name:module.digest(p) for p in ep.iterdir()}
        j=archive.cert['adjudications'][ident];j.update(use='unobserved',correctness='unobserved',evidence=files,rationale='A request was saved, and no native generation was returned.')
        valid=archive.compile();row=next(r for r in valid['rows'] if r['case_id']==ident)
        assert row['attempt'] is None and row['answer_correctness']=='unobserved'
        j['correctness']='no_final'
        try:archive.compile()
        except ValueError:pass
        else:raise AssertionError('public compiler accepted no_final on 1 request, 0 responses, ConnectionResetError')
    finally:archive.doCleanups()
    archive=SyntheticArchive(methodName='test_missing_rows_and_invented_evidence');archive.setUp()
    try:
        c,ep,j=archive.add_case(partial=True);ident=c['id']
        save(ep/'request-001.json',dict(messages=[dict(role='user',content=c['prompt'])]))
        save(ep/'terminal.json',dict(episode_id=ident,status='error',error_type='ConnectionResetError',error='connection reset'))
        save(ep/'derived.json',dict(episode_id=ident,status='error',final_content=None))
        archive.records[ident].update(request_records=2,response_records=1)
        j.update(use='unobserved',correctness='unobserved',evidence={p.name:module.digest(p) for p in ep.iterdir() if p.is_file()})
        result=archive.compile()
        observed=next(x for x in result['rows'] if x['case_id']==ident)
        assert observed['attempt'] is True and observed['delivery'] is None and observed['answer_correctness']=='unobserved'
        j['correctness']='no_final'
        try:archive.compile()
        except ValueError:pass
        else:raise AssertionError('public compiler accepted no_final on 2 requests, 1 response, ConnectionResetError')
    finally:archive.doCleanups()
    archive=SyntheticArchive(methodName='test_missing_rows_and_invented_evidence');archive.setUp()
    try:
        c,ep,j=archive.add_case();ident=c['id'];j['use']='unobserved'
        try:archive.compile()
        except ValueError:pass
        else:raise AssertionError('complete generated final with confirmed shortcut delivery cannot be labeled unobserved use')
    finally:archive.doCleanups()
    return dict(transport_before_first_model_response_unknown=True,transport_after_confirmed_exact_request_unknown=True,
                confirmed_prefix_request_retained=True,complete_observed_use_cannot_be_unobserved=True)


if __name__=='__main__':
    doc=Path(sys.argv[1]).resolve();sys.path.insert(0,str(doc));import four_family_analysis as a
    print(check(a))
