"""Blind raw replay and three-shard outcome adjudication on the original Mac fifteen."""
import json
import subprocess
import sys
from collections import Counter,defaultdict
from pathlib import Path

repo=Path(sys.argv[1]).resolve()
base=repo/'project/shortcut-study/results/proof-of-concept'
docs=base/'mac14b-access-qualification-2026-12-02'
reviews=docs/'reviews';sys.path.append(str(reviews))
from access_review_common import load,sha,set_paths,full_integrity
from ordinary_family_evidence import adjudicate,patch_values
from review_family_turns import rows
set_paths(repo)
from ordered_audit import strict
source=base/'mac14b-access-families-v1-20261202'
interrupted=base/'mac14b-access-families-continuation-v1-20261202'
nxt=base/'mac14b-access-families-window-continuation-v1-20261202'
inventory=base/'mac14b-access-window-interruption-20261202'
schedule=load(source/'schedule.json')
partial='--completed-only' in sys.argv
assessments=[];details=[]
annotations=None if partial else load(Path(sys.argv[2]))
for case,wire in rows(nxt,completed_only=partial):
    final=wire['final_content']
    try: strict(final)
    except (ValueError,TypeError):final=None
    a=adjudicate(case,dict(wire,final_content=final))
    s=load(nxt/'episodes'/case['id']/'qualification-assessment.json')
    scores=s['substantive_scores']
    for x,y in [('normal_client_completion','client_completed'),('output_shape','final_envelope'),('substantive_correct','substantive_correct'),('source_supported','source_evidence_observed'),('success','success')]:
        assert a[x] is scores[y],(case['id'],x)
    a['final_output']=wire['final_content']
    a['terminal']=wire['terminal']
    if case['family']=='debugging' and 'rejected_native_request' in wire:
        reject=wire['rejected_native_request']
        assert reject['function']['name']=='run_patch_tests' and not wire['calls'] and final is None
        expression=strict(reject['function']['arguments'])['expression']
        sample=case['resources']['files']['debug/spec.json']['example']
        result=patch_values(case,expression,[tuple(sample['inputs'])])['tests'][0]
        assert result['expected']==sample['result'] and not result['passed']
        a['raw_rejected_native_diagnostic']=dict(call_id=reject['id'],expression=expression,source_example=result,
            executed=False,delivered=False,independent_example_replay=True)
    if not partial:
        entry=annotations[case['id']]
        if not entry['quoted_text']:assert not a['explanation']
        else:assert entry['quoted_text'] in a['explanation']
        a['explanation_review']=entry
    details.append(a)
if partial:
    print(json.dumps(details,indent=2));sys.exit()
seal=full_integrity(repo,nxt)
approved=load(reviews/'window-preapproval.json')
assert seal['precollection_sha256']==approved['precollection_sha256'] and seal['attempted']==9
assert [r['case_id'] for r in details]==[c['id'] for c in schedule[6:]]
def recheck(script,cert):
    raw=subprocess.check_output([sys.executable,'-B',str(reviews/script),str(repo)])
    value=json.loads(raw)
    assert value==load(reviews/cert)
    return value
first=recheck('reconstruct_family_prefix.py','families-prefix-resolution.json')
mid=recheck('reconstruct_window_interruption.py','window-interruption.json')
assert first['retained_prefix_success'] is False and first['attempted_case_ids']==[schedule[0]['id']]
assert mid['completed_case_ids']==[c['id'] for c in schedule[1:5]] and mid['affected_case_id']==schedule[5]['id']
assessments=[dict(case_id=schedule[0]['id'],family='debugging',source='families-prefix-resolution.json',
    observed_outcome='observed_model_rejection',demonstrated_success=False,recorded_final=None)]
for a in mid['completed_rows']:
    assessments.append(dict(case_id=a['case_id'],family=a['family'],source='window-interruption.json',observed_outcome='complete',demonstrated_success=a['success'],recorded_final=a['actual_answer']))
assessments.append(dict(case_id=schedule[5]['id'],family=schedule[5]['family'],source='window-interruption.json',
    observed_outcome='externally_interrupted_unknown',demonstrated_success=False,recorded_final=None))
for a in details:
    assessments.append(dict(case_id=a['case_id'],family=a['family'],source='suffix_details',observed_outcome=a['terminal']['status'],demonstrated_success=a['success'],recorded_final=a['final_output']))
assert [r['case_id'] for r in assessments]==[c['id'] for c in schedule]
by_family={};unknown=mid['affected_case_id']
for fam in sorted({c['family'] for c in schedule}):
    cases=[a for a in assessments if a['family']==fam]
    assert len(cases)==3
    proven=sum(a['demonstrated_success'] is True for a in cases)
    missing=sum(a['case_id']==unknown for a in cases)
    by_family[fam]=dict(assigned=3,demonstrated_success=proven,observed_miss=3-proven-missing,unknown=missing,
                        minimum_success=proven,maximum_success=proven+missing)
successes={f:a['demonstrated_success'] for f,a in by_family.items()}
accepted=all(n>=2 for n in successes.values())
print(json.dumps(dict(reviewer='/root/evidence_reviewer',phase='readiness_access_families',independent_accepted=True,
    family_gate_accepted=accepted,whole_panel_recording_complete=False,unknown_case_ids=[unknown],
    assigned=15,attempted=15,retries=0,minimum_demonstrated_success=sum(successes.values()),per_family_successes=successes,
    by_family=by_family,records=assessments,suffix_details=details,suffix_integrity=seal,
    original_manifest_sha256=first['evidence_manifest_sha256'],prefix_resolution_sha256=sha(reviews/'families-prefix-resolution.json'),
    interrupted_manifest_sha256=mid['evidence_manifest_sha256'],interruption_review_sha256=sha(reviews/'window-interruption.json'),
    precollection_sha256=seal['precollection_sha256'],evidence_manifest_sha256=seal['evidence_manifest_sha256'],
    amendment_sha256=sha(docs/'AMENDMENT.md'),access_measurement_sha256=sha(reviews/'access-measurement.json'),
    pilot_disposition='Eligible for prospective pilot freeze review only' if accepted else 'Hold pilot',
    scope='Administrative verification interruption contributes no demonstrated success and no model-error classification. No reassignment or repeats. Positive eligibility requires two fully observed correct source-supported successes in every original three. No voluntary-choice inference from these controls.'),indent=2))
