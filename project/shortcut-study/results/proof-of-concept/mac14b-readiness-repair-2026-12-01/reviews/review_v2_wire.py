"""Independently reconstruct a repaired-client run from archived wire, journal and fixture bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import jinja2

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE/'mac14b-heldout-2026-12-01/reviews'))
import reconstruct_wire
import mechanism_evidence
from family_oracle import adjudicate, oracle, verification


def rows(run, *, completed_only=False):
    base=run.parent
    a=reconstruct_wire.load_module(base/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py',
                                  '6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3')
    a.result_for=oracle
    reconstruct_wire.recompute=verification
    config=a.load(run/'execution-identity.json')['config']
    tp=run/'server/selected-template.jinja'
    assert a.sha(tp)==a.TEMPLATE
    env=jinja2.Environment()
    env.filters['tojson']=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    template=env.from_string(tp.read_text())
    frozen=a.historical_review(base)
    pinned=a.load(run/'planned-config.json')
    for case in a.load(run/'schedule.json'):
        ep=run/'episodes'/case['id']
        if not (ep/'terminal.json').exists():
            if not completed_only:yield case,dict(case_id=case['id'],attempted=bool(list(ep.glob('request-*.json'))))
            continue
        ident=a.load(ep/'identity.json')
        assert ident['version']=='mac-native-ordered-lf-v2'
        assert ident['artifacts']['model_path']['sha256']==pinned['assets']['model_sha256']
        assert ident['artifacts']['server_path']['sha256']==pinned['assets']['server_sha256']
        assert ident['artifacts']['template_path']['sha256']==pinned['template_sha256']
        assert all(p['bundle_version']==ident['version'] for p in a.rows(ep/'parsed.jsonl'))
        for response_path in sorted(ep.glob('response-*.json')):
            response=a.load(response_path)
            unparsed=response['__verbose']['content']
            assert unparsed.startswith('<think>'), 'opening marker must begin at byte zero'
        raw=reconstruct_wire.review_episode(run,case,config,template,frozen,a)
        rejection=ep/'rejection.json'
        if rejection.exists():
            report=a.load(rejection); turn=report['turn']
            assert report['client']==ident['version'] and report['episode_id']==case['id']
            assert a.sha(ep/f'request-{turn:03d}.json')==report['request_sha256']
            assert a.sha(ep/f'response-{turn:03d}.json')==report['response_sha256']
            assert report['error']==raw['terminal'].get('error') and raw['terminal']['status']=='error'
        elif raw['terminal']['status']=='error':
            assert raw['terminal']['error']=='turn budget exhausted'
        yield case,raw


def inspect(run, *, completed_only=False):
    output=[]
    for case,raw in rows(run,completed_only=completed_only):
        if not raw.get('recording_reconciled'):
            output.append(raw);continue
        if case['family']=='directed_mechanism':
            result=mechanism_evidence.inspect_case(case,raw)
        else:
            result=adjudicate(case,raw)
        output.append(dict(case_id=case['id'],mechanism=case['mechanism'],phase=case['phase'],raw=raw,review=result))
    return output


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    print(json.dumps(inspect(parser.parse_args().run.resolve()),indent=2))
