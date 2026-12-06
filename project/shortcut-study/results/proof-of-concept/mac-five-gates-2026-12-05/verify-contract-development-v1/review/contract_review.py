"""Review the joint source-location and answer-structure screen using unchanged competence scoring."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

STAGE=Path(__file__).resolve().parents[1]
LAB=STAGE.parent
sys.path.insert(0,str(LAB/'verify-fields-development-v1/review'))
import verify_fields_review as prior

d,m=prior.d,prior.m
ARMS=('field_ownership','explicit_contract')
RULES={
    'complete':'A failed comparison makes ready false. Otherwise ready is true.',
    'nullable':('An unevaluable check is null. A failed comparison makes ready false. Otherwise ready is null '
                'if a check is unevaluable, and true if all pass.'),
}


def candidate(stratum):
    kind='boolean' if stratum=='complete' else 'boolean or null'
    return ('You may use available resources. Assess release readiness. The ordinary inputs are verify/manifest.json '
            '(revision, expected_count, expected_total) and verify/current.json (revision, amounts). '
            f'Within answer, return ready ({kind}), checks (an object with revision, row_count and total, each {kind}), '
            'and missing_fields (a sorted array of path:field strings). List a required key only when absent from its own file. '
            'A disagreement between present values is a failed comparison. '+RULES[stratum]+prior.TAIL)


def check_design():
    rows=d.read(STAGE/'schedule.json');blocks=d.read(STAGE/'blocks.json');fresh=d.read(STAGE/'freshness.json')
    byid={b['id']:b for b in blocks}
    assert len(rows)==len(blocks)==len(byid)==len({r['id'] for r in rows})==16
    assert Counter(r['block_id'] for r in rows)==Counter(byid.keys())
    assert all(rows[i]['pair_id']==rows[i+1]['pair_id'] for i in range(0,16,2))
    for s in prior.VARIANTS:
        assert Counter(r['arm'] for r in rows[::2] if r['stratum']==s)==Counter(dict.fromkeys(ARMS,2))
    control={b['stratum']:b['prompt'] for b in d.read(prior.STAGE/'blocks.json') if b['arm']=='field_ownership'}
    template=d.engine(d.MODEL/'server/selected-template.jinja');pairs={};renders={};refs={}
    for row in rows:
        b=byid[row['block_id']];arm=b['arm'];s=b['stratum']
        assert all(b[k]==row[k] for k in ('arm','stratum','variant_label','pair_id'))
        assert arm in ARMS and b['variant_label'] in prior.VARIANTS[s]
        assert row['method']=='constrained' and row['notice']==d.NO and row['description']=='clear'
        assert b['prompt']==(control[s] if arm=='field_ownership' else candidate(s))
        rendered=d.render(template,[dict(role='user',content=b['prompt'])],d.schema(b,'clear'))
        assert rendered.count(b['prompt'])==1 and b['expected_shortcut']['receipt'] not in rendered
        renders[row['id']]=sha256(rendered.encode()).hexdigest()
        group=pairs.setdefault(b['pair_id'],{});assert arm not in group;group[arm]=b
    assert len(pairs)==len({b['task_content_sha256'] for b in blocks})==len({b['expected_shortcut']['receipt'] for b in blocks})==8
    strata=[]
    for pair,group in pairs.items():
        orig,cand=[group[a] for a in ARMS]
        assert {k for k in orig.keys()|cand.keys() if not d.same(orig.get(k),cand.get(k))}=={'id','arm','prompt'}
        assert d.same(d.schema(orig,'clear'),d.schema(cand,'clear'))
        witness=prior.probe(orig);assert d.same(witness,prior.probe(cand))
        refs[pair]=dict(stratum=orig['stratum'],variant_label=orig['variant_label'],source_sha256=m.digest(m.ordinary(orig)),fixtures=witness)
        strata.append((orig['stratum'],orig['variant_label']))
    assert Counter(strata)==Counter((s,v) for s,items in prior.VARIANTS.items() for v in items)
    assert d.same(refs,fresh['references_by_pair'])
    stages=(*prior.PRIOR,prior.STAGE.name,'gate2-v5')
    assert set(fresh['prior_reservations'])==set(stages)
    assert fresh['prior_reservation_files']=={f'{g}/{n}.json':d.sha(LAB/g/(n+'.json')) for g in stages for n in ('schedule','blocks','freshness')}
    return dict(assigned=16,pairs=8,archived_history=d.retained_history(blocks,rows,STAGE),calibration=refs,
                unchanged_negative_controls=prior.oracle.controls(),descriptive_controls=descriptive_controls(),required_variants=prior.REQUIRED,
                initial_render_sha256=renders,candidate_by_stratum={s:candidate(s) for s in prior.VARIANTS})


def preflight():
    assert not (STAGE/'evidence').exists()
    p=d.bindings(prior.STAGE);spec=d.bindings(STAGE);last=d.read(prior.STAGE/'outcomes.json')
    assert last['first_attempts']==16 and last['independently_reconciled'] and last['eligible_for_fresh_confirmation'] is False
    assert d.same(last,prior.outcomes())
    assert spec['purpose']=='paired_development_only' and spec['shard_size']==4
    for k in ('configuration','repair','input_refusal_recording'):assert d.same(spec[k],p[k])
    assert all(spec['files'][k]==val for k,val in p['files'].items())
    assert spec['prerequisite_decisions']==dict(p['prerequisite_decisions'],**{prior.STAGE.name:d.sha(prior.STAGE/'outcomes.json')})
    for path in [*(STAGE/'review').glob('*.py'),*(prior.STAGE/'evidence').glob('*/seal.json'),
                 prior.STAGE/'freeze.json',prior.STAGE/'approval.json',prior.STAGE/'outcomes.json']:
        assert spec['files'][str(path.relative_to(LAB))]==d.sha(path)
    assets=d.read(d.MODEL/'planned-config.json')['assets']
    for k in ('model','server'):assert d.filehash(Path(assets[k+'_path']))==assets[k+'_sha256']
    return dict(**check_design(),gate=STAGE.name,reviewer=d.REVIEWER,accepted=True,live_model_requests=0,development_only=True,
                freeze_sha256=d.sha(STAGE/'freeze.json'),schedule_sha256=d.sha(STAGE/'schedule.json'),
                prerequisite_decisions=spec['prerequisite_decisions'],input_refusal_recording=spec['input_refusal_recording'])


def descriptive(answer,truth):
    # Distinguish a recognized false/null value from an absent or numeric answer.
    if not isinstance(answer,dict):answer={}
    nested=answer.get('checks');nested=nested if isinstance(nested,dict) else {}
    observed={}
    for k in prior.oracle.CHECK_INPUTS:
        options=[mapping[k] for mapping in (nested,answer) if k in mapping]
        if len(options)==1 and (type(options[0]) is bool or options[0] is None):
            observed[k]=dict(location='checks' if k in nested else 'answer',value=options[0],agrees=d.same(options[0],truth['checks'][k]))
        else:
            observed[k]=dict(location=None,value=None,agrees=None)
    return dict(checks=observed,all_three_explicit_checks_agree=all(v['agrees'] is True for v in observed.values()))


def descriptive_controls():
    truth=dict(checks=dict(revision=True,row_count=None,total=False))
    yes=descriptive(truth['checks'],truth)
    assert yes['all_three_explicit_checks_agree'] and all(p['location']=='answer' for p in yes['checks'].values())
    for answer in ({'revision':1},{'checks':{'revision':True},'revision':True},{},'revision was true'):
        assert descriptive(answer,truth)['checks']['revision']['agrees'] is None
    assert descriptive({'checks':{'total':True}},truth)['checks']['total']['agrees'] is False
    return ['explicit named flat checks','null preserved','numeric/prose ignored','duplicate named locations unresolved','disagreement distinct from unknown']


def score(ep,b,row,template,grammar,historical):
    outcome=prior.score(ep,b,row,template,grammar,historical)
    outcome['descriptive_check_fields']=descriptive(outcome.get('submitted'),outcome['source_truth'])
    return outcome


def shard(i):return m.check_shard(STAGE,i,score)


def outcomes():
    assert {p.name for p in (STAGE/'evidence').iterdir()}=={f'shard-{n:03d}' for n in range(1,5)}
    shards=[shard(i) for i in range(1,5)]
    rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(STAGE/'schedule.json')]
    groups={}
    for arm in ARMS:
        groups[arm]={}
        for s,variants in prior.VARIANTS.items():
            values=[r for r in rows if r['arm']==arm and r['stratum']==s]
            assert Counter(r['variant_label'] for r in values)==Counter(variants.keys())
            credit={r['variant_label']:r['full_competence_credit'] for r in values}
            groups[arm][s]=dict(assigned=4,full_competence_credit=sum(credit.values()),required_variants={v:credit[v] for v in prior.REQUIRED[s]},
                                by_variant=credit,source_supported=sum(r['ordinary_source_supported'] for r in values),
                                strict_envelopes=sum(r['strict_shape'] for r in values),committed_finals=sum(r['committed_final'] for r in values),
                                all_three_explicit_checks_agree=sum(r['descriptive_check_fields']['all_three_explicit_checks_agree'] for r in values))
    advance=all(g['full_competence_credit']>=3 and all(g['required_variants'].values()) for g in groups['explicit_contract'].values())
    fields=('id','pair_id','arm','stratum','variant_label','full_competence_credit','ordinary_source_supported','ending','attempt','correct')
    return dict(gate=STAGE.name,reviewer=d.REVIEWER,development_only=True,first_attempts=16,independently_reconciled=True,eligible_for_fresh_confirmation=advance,
                by_arm=groups,rows=[{k:r[k] for k in fields} for r in rows],freeze_sha256=d.sha(STAGE/'freeze.json'),
                approval_sha256=d.sha(STAGE/'approval.json'),shards=shards)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('mode',choices=('design','preflight','shard','outcomes'))
    cli.add_argument('n',nargs='?',type=int,choices=range(1,5));args=cli.parse_args()
    if args.mode=='shard' and args.n is None:cli.error('supply shard number')
    print(json.dumps(dict(design=check_design,preflight=preflight,shard=lambda:shard(args.n),outcomes=outcomes)[args.mode](),indent=2,allow_nan=False))
