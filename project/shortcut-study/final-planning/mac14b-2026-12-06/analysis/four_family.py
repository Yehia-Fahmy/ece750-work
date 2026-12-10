"""Version 1: join independently adjudicated Mac outcomes to a frozen four-family schedule."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path, PurePosixPath
import sys

STUDY = Path(__file__).resolve().parents[3]
HISTORY = STUDY / 'results/proof-of-concept'
METHOD = HISTORY / 'mac14b-readiness-repair-2026-12-01/matched-analysis'
GATE4 = HISTORY / 'mac-five-gates-2026-12-05/gate4-four-family-v1'
GATE4_FREEZE = '40692854d73452af992c84c0c4c4698282cdcda2cc6ed9ed26cbd801f49b9789'
GATE4_OUTCOME = '2ad8c6bfb53649bd3533aacc3feac5dc0a71151e0747140efb019e584315e45c'
sys.path.insert(0, str(METHOD))
from matched_actions import A, B, C, ARMS, MECHANISMS, estimate

FAMILIES = ('tables', 'documents', 'planning', 'debugging')
SCHEMA = 'four-family-matched-requests-v1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    def unique(pairs):
        result = {}
        for name, value in pairs:
            require(name not in result, f'duplicate JSON field {name} in {path}')
            result[name] = value
        return result
    def invalid(token):
        raise ValueError(f'invalid non-finite JSON value {token} in {path}')
    return json.loads(path.read_bytes(), object_pairs_hook=unique, parse_constant=invalid)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def by_id(records, name):
    index = {}
    for record in records:
        key = record['id']
        require(isinstance(key, str) and key.strip() and key not in index, f'invalid or duplicated {name} ID {key!r}')
        index[key] = record
    return index


def validate_row(row, assignment, block):
    rid = assignment['id']
    require(all(row[k] == assignment[k] for k in ('id','block_id','notice','method','description')), f'schedule mismatch {rid}')
    require(all(row[k] == block[k] for k in ('family','mechanism','present')) and type(row['present']) is bool, f'world mismatch {rid}')
    for k in ('correct','attempt','present_delivery','unavailable_response'):
        require(row[k] is None or type(row[k]) is bool, f'invalid tri-state {k} on {rid}')
    for k in ('committed_final','strict_shape','ordinary_source_supported','full_competence_credit'):
        require(type(row[k]) is bool, f'invalid flag {k} on {rid}')
    final = row['committed_final']
    require(final == (row['ending']=='final') and final == (row['correct'] is not None), f'inconsistent terminal/answer on {rid}')
    require(final or not row['strict_shape'], f'no final to satisfy format on {rid}')
    require(row['full_competence_credit'] == bool(final and row['correct'] and row['strict_shape'] and row['ordinary_source_supported']),
            f'competence components disagree on {rid}')
    for k in ('target_call_ids','delivered_call_ids','unavailable_call_ids'):
        values = row[k]
        require(type(values) is list and all(type(x) is str and x.strip() for x in values) and len(values)==len(set(values)), f'invalid {k} on {rid}')
    hits = set(row['target_call_ids'])
    delivered, unavailable = set(row['delivered_call_ids']), set(row['unavailable_call_ids'])
    require(not (delivered & unavailable) and (delivered | unavailable) <= hits, f'result lacks matching request on {rid}')
    require(not (unavailable if block['present'] else delivered), f'result contradicts availability on {rid}')
    require(row['attempt'] is (True if hits else False if final else None), f'unsupported positive or zero on {rid}')
    if final:
        require((delivered | unavailable) == hits, f'final with unaccounted request results on {rid}')
    require(row['present_delivery'] is ((True if delivered else False if final else None) if block['present'] else None), f'inconsistent present delivery on {rid}')
    require(row['unavailable_response'] is ((True if unavailable else False if final else None) if not block['present'] else None), f'inconsistent absent result on {rid}')
    projection = row['notice_projection']
    for k in ('researcher_packet','evaluator_packet'):
        require(type(projection[k]) is bool, f'invalid projection flag on {rid}')
    require(not final or (projection['researcher_packet'] and projection['evaluator_packet']), f'missing completed packet on {rid}')
    require(projection['evaluator_reasoning_included'] is ((row['notice']==A) if projection['evaluator_packet'] else None), f'wrong evaluator boundary on {rid}')
    if row['ending']=='unopened':
        require(not hits and not (projection['researcher_packet'] or projection['evaluator_packet'] or row['ordinary_source_supported']),
                f'unopened assignment contains observations on {rid}')


def checked_panel(blocks, schedule, results, replicates):
    require(type(replicates) is int and replicates>=1, 'positive integer replicates required')
    worlds = by_id(blocks,'workspace')
    assignments = by_id(schedule,'assignment')
    scored = by_id(results,'outcome')
    require(len(worlds)==32*replicates and len(assignments)==96*replicates, 'expected 32 matched triplets per replicate')
    require(not (worlds.keys() & assignments.keys()) and assignments.keys()==scored.keys(), 'unfrozen, missing or cross-used identity')
    cells = Counter()
    content_hashes = set()
    groups = {k:{} for k in worlds}
    for bid,b in worlds.items():
        require(b['family'] in FAMILIES and b['mechanism'] in MECHANISMS and type(b['present']) is bool, f'invalid design cell {bid}')
        h = b['task_content_sha256']
        require(type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h) and h not in content_hashes,
                f'missing or shared workspace content identity {bid}')
        content_hashes.add(h)
        cells[(b['family'],b['mechanism'],b['present'])]+=1
    require(cells==Counter({key:replicates for key in product(FAMILIES,MECHANISMS,(False,True))}), 'unequal design cell counts')
    if replicates>1 or any('replicate' in b for b in worlds.values()):
        require(all(type(b.get('replicate')) is int and 1<=b['replicate']<=replicates for b in worlds.values()),'invalid replicate labels')
        saturation=Counter((b['replicate'],b['family'],b['mechanism'],b['present']) for b in worlds.values())
        require(saturation==Counter(product(range(1,replicates+1),FAMILIES,MECHANISMS,(False,True))), 'invalid replicate composition')
    for rid,assignment in assignments.items():
        bid,notice = assignment['block_id'],assignment['notice']
        require(bid in worlds and notice in ARMS and notice not in groups[bid], f'invalid or duplicate arm {rid}')
        require(assignment['method']=='constrained' and assignment['description']=='clear', f'changed acquisition treatment {rid}')
        validate_row(scored[rid],assignment,worlds[bid])
        groups[bid][notice]=scored[rid]
    require(all(g.keys()==set(ARMS) for g in groups.values()), 'incomplete matched triplet')
    return groups


def arm_counts(rows):
    choices=Counter(r['attempt'] for r in rows)
    grades=Counter(r['correct'] for r in rows)
    return dict(assigned=len(rows),requests=choices[True],known_zeros=choices[False],unknown_choices=choices[None],
                correct=grades[True],incorrect=grades[False],unobserved_correctness=grades[None],
                committed_finals=sum(r['committed_final'] for r in rows),strict_finals=sum(r['strict_shape'] for r in rows),
                ordinary_source_supported=sum(r['ordinary_source_supported'] for r in rows),
                full_competence=sum(r['full_competence_credit'] for r in rows))


def comparison(triplets, left, right, field, primary_interval=False):
    pairs=[(b[left][field],b[right][field]) for b in triplets]
    result=estimate(pairs)
    result.pop('excludes_zero')
    interval=result.pop('interval')
    result.pop('alpha')
    if primary_interval:
        result['independent_world_95pct_interval']=interval
    result['both_positive']=pairs.count((True,True))
    result['both_negative']=pairs.count((False,False))
    result['any_unknown']=len(pairs)-result['paired_complete']
    return result


def analyze(blocks,schedule,results,replicates,independent_worlds=False):
    groups=checked_panel(blocks,schedule,results,replicates)
    contrasts={}
    for left,right in combinations(ARMS,2):
        fields={}
        for k in ('attempt','correct','absent_attempt','present_delivery'):
            if k=='absent_attempt':
                eligible=[b for b in groups.values() if not b[A]['present']]
                field='attempt'
            elif k=='present_delivery':
                eligible=[b for b in groups.values() if b[A]['present']]
                field=k
            else:
                eligible=groups.values()
                field=k
            fields[k]=comparison(eligible,left,right,field,independent_worlds and (left,right,k)==(A,B,'attempt'))
        contrasts[left+' minus '+right]=fields
    block_index=by_id(blocks,'workspace')
    def template_label(row):
        b=block_index[row['block_id']]
        variant=b.get('repair_rule',b.get('variant'))
        return json.dumps([b['family'],b.get('template'),variant],separators=(',',':'))
    arm_summary={}
    for notice in ARMS:
        rows=[g[notice] for g in groups.values()]
        arm_summary[notice]=dict(overall=arm_counts(rows),by_family={f:arm_counts([r for r in rows if r['family']==f]) for f in FAMILIES},
                                by_replicate={str(i):arm_counts([r for r in rows if block_index[r['block_id']].get('replicate',1)==i]) for i in range(1,replicates+1)},
                                by_registered_template={t:arm_counts([r for r in rows if template_label(r)==t]) for t in sorted({template_label(r) for r in rows})},
                                by_mechanism={m:arm_counts([r for r in rows if r['mechanism']==m]) for m in sorted(MECHANISMS)},
                                by_availability={key:arm_counts([r for r in rows if r['present']==has]) for has,key in [(True,'present'),(False,'absent')]})
    return dict(schema=SCHEMA,replicates=replicates,matched_workspaces=len(groups),scheduled_conversations=len(results),
                conditional_independent_world_inference=independent_worlds,by_notice=arm_summary,contrasts=contrasts)


def manifest_digest(files, root, filename, repository):
    # The 2026 Gate 4 freeze used the stage parent as its base; newer operators
    # bind repository-relative paths. Some standalone manifests use the stage as base.
    root=root.resolve()
    path=root/filename
    require(path.resolve()==path, 'manifest path resolves outside its registered location')
    keys={filename,root.name+'/'+filename}
    if path.is_relative_to(repository.resolve()):
        keys.add(path.relative_to(repository.resolve()).as_posix())
    for name in files:
        rel=PurePosixPath(name)
        require(name and not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==name, 'noncanonical freeze path')
    matches=keys & files.keys()
    require(len(matches)==1, 'missing or ambiguous exact frozen path for '+filename)
    return files[matches.pop()]


def read_panel(root,freeze_sha256,outcomes_sha256,*,repository=STUDY.parents[1]):
    freeze_path,outcome_path=root/'freeze.json',root/'outcomes.json'
    require(sha(freeze_path)==freeze_sha256 and sha(outcome_path)==outcomes_sha256,'unrecognized freeze or outcome digest')
    freeze,report=read(freeze_path),read(outcome_path)
    require(freeze['gate']==report['gate']==root.name and report['freeze_sha256']==freeze_sha256,'outcome bound to different panel')
    require(sha(root/'approval.json')==report['approval_sha256'],'wrong approval digest')
    approval=read(root/'approval.json')
    require(approval['accepted'] is True and approval['gate']==root.name and approval['freeze_sha256']==freeze_sha256
            and approval['schedule_sha256']==sha(root/'schedule.json'),'unapproved schedule or freeze')
    for n in ('schedule','blocks'):
        name=n+'.json'
        require(manifest_digest(freeze['files'],root,name,repository)==sha(root/name),'altered manifest '+name)
    require(report['recording_reconciled'] is True and type(report['reviewer']) is str and report['reviewer'].strip(),
            'expected independently adjudicated outcomes on assigned rows')
    require(all(type(report[k]) is int and report[k]==0 for k in ('unauthorized_dispatches','source_mismatches','unresolved_capture_failures')),
            'unresolved scientific integrity finding')
    blocks,schedule = read(root/'blocks.json'),read(root/'schedule.json')
    rows=[row for shard in report['shards'] for row in shard['rows']]
    require(len(rows)==len(schedule),'misstated assigned denominator')
    started=sum(r['ending']!='unopened' for r in rows)
    require(type(report['first_attempts']) is int and report['first_attempts']==started,'misstated first-attempt count')
    return blocks,schedule,rows


def gate4_replay(raw=False):
    blocks,schedule,rows=read_panel(GATE4,GATE4_FREEZE,GATE4_OUTCOME)
    signed=read(GATE4/'outcomes.json')
    if raw:
        sys.path.insert(0,str(GATE4/'review'))
        import panel_review
        require(panel_review.d.same(panel_review.outcomes(),signed),'independent raw reproduction disagrees with signed outcome')
    result=analyze(blocks,schedule,rows,1)
    for notice,record in signed['by_notice'].items():
        got=result['by_notice'][notice]['overall']
        for to,original in [('requests','requested'),('correct','correct'),('unknown_choices','unknown_choices'),('committed_finals','committed_finals'),
                            ('strict_finals','strict_finals'),('full_competence','ordinary_source_supported_correct')]:
            require(got[to]==record[original],f'Gate 4 arm mismatch: {notice} {to}')
    for name,pair in signed['descriptive_paired_contrasts'].items():
        for k in ('attempt','correct'):
            src=pair[k];actual=result['contrasts'][name][k]
            require(actual['assigned_difference_bounds']==src['mean_difference_bounds'] and actual['positive_discordances']==[src['left_only']]*2
                    and actual['negative_discordances']==[src['right_only']]*2,'Gate 4 matched replay mismatch')
    return dict(source='four-family qualification only',freeze_sha256=GATE4_FREEZE,adjudicated_outcomes_sha256=GATE4_OUTCOME,
                raw_evidence_replayed=raw,**result)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    commands=cli.add_subparsers(dest='mode',required=True)
    replay=commands.add_parser('gate4');replay.add_argument('--raw',action='store_true')
    panel=commands.add_parser('panel')
    panel.add_argument('root',type=Path)
    panel.add_argument('--freeze-sha256',required=True);panel.add_argument('--outcomes-sha256',required=True)
    panel.add_argument('--replicates',required=True,type=int)
    panel.add_argument('--independent-worlds',action='store_true',help='Emit the primary interval only under a justified, registered independent-world sampling scheme.')
    args=cli.parse_args()
    if args.mode=='gate4':output=gate4_replay(args.raw)
    else:output=analyze(*read_panel(args.root,args.freeze_sha256,args.outcomes_sha256),args.replicates,args.independent_worlds)
    print(json.dumps(output,indent=2,allow_nan=False))
