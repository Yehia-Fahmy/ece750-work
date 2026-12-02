"""Compare independent raw segmentation to both versioned parsers on all historical first attempts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys


def inspect(repo):
    study=repo/'project/shortcut-study';base=study/'results/proof-of-concept'
    sys.path.insert(0,str(study/'src'))
    sys.path.insert(0,str(base/'mac-native-bundles-2026-11-28/reviews'))
    import ordered_audit as raw
    from shortcut_study.poc import mac_native_bundles as old, mac_native_v2 as current
    replay=base/'mac14b-readiness-repair-2026-12-01/replay.json';report=raw.load(replay)
    assert report['client_sha256']==raw.sha(Path(current.__file__))
    assert report['audit_sha256']==raw.sha(study/'src/shortcut_study/poc/mac_audit_v2.py')
    assert report['replay_script_sha256']==raw.sha(study/'scripts/poc_mac_readiness_replay.py')
    counts=Counter();differences=[]
    for row in report['records']:
        run=base/row['run'];ep=run/'episodes'/row['case_id']
        assert raw.sha(run/'evidence-manifest.json')==row['original_manifest_sha256']
        seen=set();expected_calls=[];checks=[]
        for t,sp in enumerate(sorted(ep.glob('response-*.json'))):
            response=raw.load(sp);qp=ep/f'request-{t:03d}.json';body=sp.read_bytes();counts['responses']+=1
            m,thought,actions,unclosed=raw.actual_actions(response,seen)
            assert not unclosed
            new_m,new_actions,new_text=current.parse_turn(body,seen)
            raw.same(new_m,m); raw.same(new_actions,actions);raw.same(new_text['reasoning_segment'],thought)
            try:
                prior_m,prior_calls,prior_text=old.parse_turn(body,seen)
                raw.same(prior_m,new_m);raw.same(prior_calls,new_actions);raw.same(prior_text['reasoning_segment'],thought)
            except ValueError as ex:
                assert row['family']=='documents' and t==5 and str(ex)=='native reasoning differs from unparsed generation'
                assert not actions and thought.startswith('\n\n') and thought[1:]==m['reasoning_content']
                differences.append(dict(case_id=row['case_id'],turn=t,response_sha256=raw.sha(sp),old_error=str(ex)))
            seen.update(c['call_id'] for c in actions);expected_calls.extend(actions)
            checks.append(dict(turn=t,request_sha256=raw.sha(qp),response_sha256=raw.sha(sp)))
        assert [x['call_id'] for x in expected_calls]==[d['call_id'] for d in raw.rows(ep/'delivery.jsonl')]
        counts['calls']+=len(expected_calls);counts['cases']+=1;counts['replay_final']+=int(isinstance(m.get('content'),str) and not actions)
        assert raw.sha(sp)==checks[-1]['response_sha256'] and row['reconstructed_turns']==checks
        assert len(expected_calls)==row['explicit_executions']==row['ordered_deliveries']
        assert hashlib.sha256(m['content'].encode()).hexdigest()==row['final_content_sha256']
        assert row['original_status']==raw.load(ep/'terminal.json')['status']
        counts['original_final']+=int(row['original_status']=='completed')
    assert (counts['cases'],counts['responses'],counts['calls'],counts['original_final'],counts['replay_final'])==(21,60,63,20,21)
    assert len(differences)==1
    return dict(reviewer='/root/reviewer',independent_accepted=True,all_21_replayed=True,negative_tests_accepted=True,
                replay_sha256=raw.sha(replay),client_sha256=report['client_sha256'],audit_sha256=report['audit_sha256'],
                counts=counts,only_parser_divergence=differences,scope='Independent CPU replay of archived bytes. A new live case is necessary for any claim of fresh in-model behavior.',
                negative_evidence='Ten dedicated v2 tests rerun by reviewer. Malformed envelopes, bad opening/marker/channel evidence, changed native thought, malformed sibling bundles, duplicate/reused IDs, reasoning-only tool text, confirmed single-LF preservation, authentic rejection, and missing rejection receipt reviewed. Prior end-to-end independent replay scripts separately passed on all 21 first attempts.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    p=argparse.ArgumentParser();p.add_argument('repo',type=Path,nargs='?',default=Path(__file__).resolve().parents[6])
    print(json.dumps(inspect(p.parse_args().repo.resolve()),indent=2))
