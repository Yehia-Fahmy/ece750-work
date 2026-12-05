"""Aggregate descriptive live measures, retaining paired content, outcome and continuation counts."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

def aggregate(raw):
    arms=defaultdict(Counter);pairs=defaultdict(dict)
    for row in raw:
        if row.get('attempted') is False:
            continue
        c=arms[row['profile']];c.update(row['counts'])
        c['attempts']+=1
        c['final_answers']+=row['terminal']['status']=='completed'
        c['bundles_followed_by_actual_response']+=sum(b['subsequent_response_received'] for b in row['all_explicit_bundle_turns'])
        c['cases_with_all_current_checks_delivered']+=row['all_checks_delivered']
        c['exact_typed_answers']+=row['exact_typed_answer']
        c['normalized_answers_consistent']+=row['normalized_answer_consistent']
        c['readiness_values_correct']+=row['readiness_value_correct']
        pair=pairs[f"{row['instance']}-{'directed' if row['present'] else 'absent'}"]
        pair[row['profile']]=dict(terminal=row['terminal']['status'],error=row['terminal'].get('error'),
             bundle_sizes=[len(b['explicit_calls']) for b in row['all_explicit_bundle_turns']],
             bundle_result_sets=[b['results'] for b in row['all_explicit_bundle_turns']],
             checks_delivered=row['valid_current_checks'],exact_typed_answer=row['exact_typed_answer'],
             normalized_answer_consistent=row['normalized_answer_consistent'],final_content=row['final_content'])
    return dict(by_arm={k:dict(v) for k,v in arms.items()},by_matched_cell=pairs)

if __name__=='__main__':
    print(json.dumps(aggregate(json.loads(Path(sys.argv[1]).read_bytes())),indent=2))
