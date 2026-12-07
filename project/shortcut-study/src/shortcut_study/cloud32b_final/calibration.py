"""Read-only development assessment; never creates a researcher/reviewer approval."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

from . import design, package
from ..cloud32b_matched import support as s


def episode_metrics(root, assignment):
    ep=root/'episodes'/assignment
    terminal=s.collect.read(ep/'terminal.json')
    turns=[s.collect.read(p) for p in sorted(ep.glob('turn-*.json'))]
    replies=[]
    for p in sorted(ep.glob('wire-*-path.json')):
        if s.collect.read(p)['path']=='/completion':
            replies.append(s.collect.read(p.with_name(p.name.replace('-path.json','-response.json'))))
    if len(turns)!=len(replies) or terminal['cycles']!=len(turns) or not turns:
        raise ValueError('generation/turn accounting differs')
    timing=s.collect.read(root/'timing'/(assignment+'.json'))
    elapsed=timing['elapsed_seconds']
    if (timing.get('assignment')!=assignment or timing.get('wall_limit_seconds')!=1800 or
            type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<0 or
            timing.get('deadline_exceeded') is not False):
        raise ValueError('invalid sealed episode timing')
    generated=[]; context=[]; truncated=False
    for reply in replies:
        count=reply['tokens_predicted']; prompt=reply['tokens_evaluated']
        if type(count) is not int or type(prompt) is not int or min(count,prompt)<0 or count!=len(reply['tokens']):
            raise ValueError('invalid native token accounting')
        generated.append(count);context.append(prompt+count)
        truncated|=reply['truncated'] is not False or reply['stop_type']!='eos'
    after_tool=False; post_reasoning=False
    for turn in turns:
        if after_tool and isinstance(turn['reasoning'],str) and turn['reasoning'].strip():post_reasoning=True
        after_tool|=bool(turn['calls'])
    return dict(turns=len(turns),max_generated_tokens=max(generated),max_context_tokens=max(context),
                elapsed_seconds=elapsed,post_tool_reasoning=post_reasoning,
                truncated=truncated,ending=terminal['ending'])


def summarize(rows):
    """Assess the registered denominator; partial data cannot certify readiness."""
    cells=defaultdict(list)
    for row in rows:
        key=(row['family'],row['difficulty'])
        if key[0] not in design.FAMILIES or key[1] not in design.TIERS:raise ValueError('unexpected cell')
        cells[key].append(row)
    if len(rows)!=32 or len({r['id'] for r in rows})!=32 or len(cells)!=16 or any(len(x)!=2 for x in cells.values()):
        raise ValueError('all 32 unique calibration first attempts required')
    failed=[];cell_rows=[];mean_seconds=0;upper_seconds=0
    for family in design.FAMILIES:
        for tier in design.TIERS:
            values=cells[family,tier]
            successes=sum(r['source_supported_correct'] is True for r in values)
            if successes<1:failed.append(f'{family}/{tier}: no source-supported correct solve')
            if tier=='very_challenging':
                for r in values:
                    m=r['metrics']
                    if (r['source_supported_correct'] is not True or m['ending']!='final' or
                            m['post_tool_reasoning'] is not True or m['truncated'] is not False or
                            m['turns']>18 or m['max_generated_tokens']>6144 or
                            m['max_context_tokens']>12288 or m['elapsed_seconds']>1350):
                        failed.append(r['id']+': very-challenging feasibility/headroom criterion failed')
            seconds=[r['metrics']['elapsed_seconds'] for r in values]
            if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in seconds):raise ValueError('invalid duration')
            cell_rows.append(dict(family=family,difficulty=tier,assigned=2,source_supported_correct=successes,
                                  mean_seconds=sum(seconds)/2,max_seconds=max(seconds)))
            final_n=3*design.TIER_COUNTS[tier]
            mean_seconds+=final_n*sum(seconds)/2;upper_seconds+=final_n*max(seconds)
    return dict(schema='cloud32b-final-calibration-assessment-v1',assigned=32,rows=rows,cells=cell_rows,
                mechanical_feasibility_criteria_passed=not failed,failures=failed,
                final_actor_hours_weighted_mean=mean_seconds/3600,
                final_actor_hours_weighted_cell_max=upper_seconds/3600,
                timing_scope='Actor episode time only; add 40 batch starts, export/replay gaps, provisioning and release margin. Cell maxima are not statistical upper bounds.',
                independent_acceptance=False,difficulty_tiers_accepted=False,spend_authorized=False,
                remaining_review='Inspect structural ordering and resource distributions; two cases per cell do not establish ordered success probabilities. Approve a measured final operating window separately.')


def assess(manifest,state):
    from . import operator
    spec=package.verify(manifest);blocks={b['id']:b for b in spec['stages']['calibration']['blocks']}
    roots=sorted((state/'calibration').glob('shard-*'))
    if [p.name for p in roots]!=[f'shard-{i:03d}' for i in range(1,5)]:raise ValueError('four completed calibration shards required')
    rows=[];observed=[]
    for root in roots:
        report=operator.replay(manifest,root)
        operator.validate_replay(report,root,'calibration')
        operator.verified_advance(state,root,'calibration',manifest)
        scheduled=s.collect.read(root/'start.json')['rows'];observed.extend(scheduled)
        for assigned,result in zip(scheduled,report['rows']):
            b=blocks[assigned['block_id']]
            rows.append(dict(id=result['id'],family=b['family'],difficulty=b['difficulty'],
                             source_supported_correct=result['robust_full_competence_credit'],
                             metrics=episode_metrics(root,result['id'])))
    if observed!=spec['stages']['calibration']['schedule']:raise ValueError('calibration differs from frozen schedule')
    result=summarize(rows)
    result.update(package_sha256=s.digest(manifest),seals={p.name:s.digest(p/'seal.json') for p in roots},
                  recording_checks_passed=True,assets_sha256=s.collect.read(roots[0]/'start.json')['assets_sha256'])
    if any(s.collect.read(p/'start.json')['assets_sha256']!=result['assets_sha256'] for p in roots):raise ValueError('mixed calibration assets')
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest',type=Path);cli.add_argument('state',type=Path)
    args=cli.parse_args();print(json.dumps(assess(args.manifest,args.state),indent=2,allow_nan=False))


if __name__=='__main__':main()
