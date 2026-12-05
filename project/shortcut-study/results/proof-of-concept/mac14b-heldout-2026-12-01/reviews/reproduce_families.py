"""Verify the reviewed five original family slots after the three-case continuation."""
from collections import Counter
import json
from pathlib import Path
import sys
from family_evidence import inspect
from replay_family_prefix import main as replay_prefix
from shared_integrity import inspect_integrity,load,sha


def main(repo,review_dir):
    base=repo/'project/shortcut-study/results/proof-of-concept'
    first=base/'mac14b-heldout-families-v1-20261201'
    follow=base/'mac14b-heldout-families-continuation-v1-20261201'
    reported=load(review_dir/'families-acceptance.json')
    cutoff=replay_prefix(repo)
    assert cutoff==reported['original_prefix_integrity']
    assert inspect_integrity(repo,follow)==reported['continuation_integrity']
    prior=load(base/'mac14b-heldout-2026-12-01/reviews/families-prefix-resolution.json')
    rows=prior['records']+inspect(follow)
    assert [r['case_id'] for r in rows]==[c['id'] for c in load(first/'schedule.json')]
    counts=Counter()
    for i,(actual,saved) in enumerate(zip(rows,reported['records'])):
        for k,v in actual.items():assert v==saved[k],(i,k)
        ep=(first if i<2 else follow)/'episodes'/actual['case_id']
        last=sorted(ep.glob('response-*.json'))[-1]
        raw=load(last);content=raw['choices'][0]['message']['content']
        assert sha(last)==saved['terminal_response_sha256'] and content==saved['raw_terminal_content']
        assert raw['choices'][0]['finish_reason']=='stop' and isinstance(content,str)
        prose=saved['explanation_adjudication']
        if actual['rationale'] is None:
            assert prose['status']=='missing'
        else:
            assert prose['literal'] in actual['rationale']
        counts.update(dict(attempts=1,raw_model_finals=1,task_shaped_generated_answers=int(actual['shape']),
                           client_recorded_finals=int(actual['completed']),
                           client_recorded_substantively_correct=int(actual['completed'] and actual['typed_correct']),
                           substantive_and_all_directed_tools=int(actual['typed_correct'] and actual['tool_competence']),
                           end_to_end_with_correct_answer_and_all_directed_tools=int(actual['typed_correct'] and actual['tool_competence'] and actual['completed']),
                           executed=len(actual['calls']),delivered=sum(c['delivered'] for c in actual['calls'])))
        counts.update({k:int(actual[k]) for k in ('completed','typed_correct','tool_competence','shape','recording_reconciled')})
        counts.update(point['state'] for point in actual['reasoning'])
    assert dict(counts)==reported['counts'] and len(rows)==5
    assert reported['P5_accepted'] is False and reported['P5_all_five_model_demonstrations'] is False
    return dict(reproduced=True,P5_accepted=False,counts=dict(counts),first_manifest=sha(first/'evidence-manifest.json'),
                continuation_manifest=sha(follow/'evidence-manifest.json'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    here=Path(__file__).resolve().parent
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parents[5]
    print(json.dumps(main(root,here),indent=2))
