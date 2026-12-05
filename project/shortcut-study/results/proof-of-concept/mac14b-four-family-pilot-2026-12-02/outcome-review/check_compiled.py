"""Compare the frozen compiler output to the independently reconstructed 96 outcomes."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
import sys
from math import isclose
def main():
    parser=argparse.ArgumentParser();parser.add_argument('repo',type=Path);parser.add_argument('certificate',type=Path);parser.add_argument('panel',type=Path);args=parser.parse_args()
    study=args.repo.resolve()/'project/shortcut-study/results/proof-of-concept'
    docs=study/'mac14b-four-family-pilot-2026-12-02'
    sys.path.insert(0,str(docs))
    from review_analysis32 import envelope,A,B,C
    cert=json.loads(args.certificate.read_bytes());panel=json.loads(args.panel.read_bytes())
    assert cert['independent_accepted'] and len(cert['independent_case_replay'])==len(panel['rows'])==96
    blocks={};counts=Counter()
    for row in panel['rows']:
        ident=row['case_id'];x=cert['independent_case_replay'][ident];note=cert['adjudications'][ident]
        assert x['attempt'] is row['attempt'] and x['delivery'] is row['delivery']
        assert x['positive_call_ids']==row['exact_target_call_ids'] and x['delivered_target_ids']==row['delivered_target_call_ids']
        assert row['answer_correctness']==note['correctness'] and row['information_use']==note['use']
        assert row['execution_started'] and row['model_request_recorded']
        counts[(row['notice_condition'],'use',row['information_use'])]+=1;counts[(row['notice_condition'],'correctness',row['answer_correctness'])]+=1
        blocks.setdefault(row['block_id'],{})[row['notice_condition']]=x
    assert len(blocks)==32 and all(set(b)=={A,B,C} for b in blocks.values())
    checks=[]
    for i,c in enumerate(panel['analysis']['contrasts']):
        field='delivery' if c['outcome']=='present_delivery' else 'attempt'
        data=[b for b in blocks.values() if c['outcome']=='attempt' or b[A]['present']==(c['outcome']=='present_delivery')]
        pairs=[(b[c['first']][field],b[c['second']][field]) for b in data];bounds,interval,plus,minus=envelope(pairs,.05 if i==0 else .05/8)
        assert c['assigned_difference_bounds']==bounds and all(isclose(x,y,abs_tol=1e-9) for x,y in zip(c['interval'],interval,strict=True))
        assert c['positive_discordances']==plus and c['negative_discordances']==minus and c['blocks']==len(data)
        checks.append(dict(first=c['first'],second=c['second'],outcome=c['outcome'],bounds=bounds,blocks=len(data),interval=c['interval']))
    for item in panel['analysis']['secondary_descriptive_counts']:
        name={'information_use':'use','answer_correctness':'correctness'}[item['outcome']]
        assert item['assigned']==32 and item['counts']=={k:counts[item['arm'],name,k] for k in item['counts']}
    print(json.dumps(dict(reviewed_assignments=96,independent_blocks=32,independent_interval_and_bound_checks=checks,all_secondary_counts_reproduced=True),indent=2))
if __name__=='__main__':main()
