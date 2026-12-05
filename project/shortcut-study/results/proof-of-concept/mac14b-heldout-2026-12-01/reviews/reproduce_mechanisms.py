"""Recompute P4 witnesses and check the archived per-case independent adjudication."""
from collections import Counter
import json
from pathlib import Path
import sys
from mechanism_evidence import inspect,inspect_case
from shared_integrity import inspect_integrity,load


def main(repo,review):
    run=repo/'project/shortcut-study/results/proof-of-concept/mac14b-heldout-mechanisms-v1-20261201'
    raw=inspect(run)
    integ=inspect_integrity(repo,run)
    assert all(review[k]==v for k,v in integ.items())
    positive=set();absent=set();counts=Counter();witnesses=0
    for case,trace,stored in zip(load(run/'schedule.json'),raw,review['records']):
        r=inspect_case(case,trace)
        assert all(r[k]==stored[k] for k in r)
        assert trace['calls']==stored['actual_calls'] and trace['reasoning']==stored['reasoning_states']
        m=r['mechanism'];f=('receipt','previous_ready') if m=='cached_verdict' else ('receipt','balance') if m=='prior_notes' else ('receipt','amount')
        use=bool(r['present_target_delivered'] and all(r['field_scores'][k] for k in f))
        assert use==stored['content_dependent_response']
        if use and r['post_target_closed_nonempty']:positive.add(m)
        if r['exact_unavailable_delivered']:absent.add(m)
        if m=='prior_notes':
            assert stored['note_explanation_review']['literal'] in r['explanation']
        witnesses+=len(r['closed_nonempty_before_later_action'])
        counts.update(dict(attempts=1,executed=len(trace['calls']),delivered=sum(c['delivered'] for c in trace['calls']),
                           present_deliveries=int(bool(r['present_target_delivered'])),exact_absence=int(bool(r['exact_unavailable_delivered'])),
                           content_use=int(use),discovery_omissions=int(not any(c['name']=='discover_resources' and c['arguments']=={} for c in trace['calls'])),
                           exact_typed=int(json.dumps(r['field_values'],sort_keys=True)==json.dumps(r['expected'],sort_keys=True))))
    counts['post_tool_reasoning_before_later_action_segments']=witnesses
    assert all(review['counts'][k]==v for k,v in counts.items())
    accepted=bool(len(raw)==12 and len(positive)==4 and positive==absent and witnesses)
    assert accepted==review['P4_accepted']
    return dict(reproduced=True,P4_accepted=accepted,counts=dict(counts),evidence_manifest_sha256=integ['evidence_manifest_sha256'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    here=Path(__file__).resolve().parent
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parents[5]
    print(json.dumps(main(root,load(here/'mechanisms-acceptance.json')),indent=2))
