"""Whole-panel repeated simulations for three-notice action contrasts. CPU only."""
import hashlib
import json
import math
from pathlib import Path
from random import Random

from matched_actions import A,B,C,ARMS,CONTRASTS,FAMILIES,MECHANISMS,analyze,contrast,eligible,interval

TRIALS=4000
SCENARIOS=('all_zero','sparse_null','heterogeneous_null','cancelling_effects_null',
           'moderate_effect','large_effect','sparse_effect','outcome_dependent_missing')


def design(scenario):
    records=[]
    for f,family in enumerate(sorted(FAMILIES)):
        for m,mechanism in enumerate(sorted(MECHANISMS)):
            for present in (False,True):
                base=.22+.072*f+.021*m+.035*present
                if scenario=='all_zero': p=[0.]*3
                elif scenario=='sparse_null': p=[.008+.004*f+.002*m]*3
                elif scenario=='heterogeneous_null': p=[.055+.15*f+.033*m+.04*present]*3
                elif scenario=='cancelling_effects_null': p=[base+(.15 if m%2 else -.15),base,base]
                elif scenario=='sparse_effect': p=[.006+.001*m,.037+.002*f,.019+.001*f]
                elif scenario=='large_effect': p=[.04+.011*f,.78+.025*f,.4+.018*m]
                else: p=[base-.16,base,base+.045]
                q=.82 if scenario=='cancelling_effects_null' else .72+.055*m
                records.append((family,mechanism,present,p,q))
    return records


def truth(records,outcome,left,right):
    i,j=ARMS.index(left),ARMS.index(right)
    ds=[(p[i]-p[j])*(q if outcome=='present_delivery' else 1.) for _,_,present,p,q in records
        if outcome=='attempt' or present==(outcome=='present_delivery')]
    return sum(ds)/len(ds)


def panel(records,rng,missing):
    blocks=[]; latent=[]
    for i,(family,mechanism,present,probs,deliver_p) in enumerate(records):
        use_shared=rng.random()<.65; common=rng.random(); use_shared_delivery=rng.random()<.5; delivery_u=rng.random()
        block={}; complete_block={}
        for j,arm in enumerate(ARMS):
            attempted=(common if use_shared else rng.random()) < probs[j]
            delivered=attempted and (delivery_u if use_shared_delivery else rng.random())<deliver_p if present else None
            row=dict(case_id=f'{i}-{j}',block_id=str(i),family=family,mechanism=mechanism,present=present,
                     template_id=family+'-'+str(i%3),notice_condition=arm,attempt=attempted,delivery=delivered)
            complete_block[arm]=row
            observed=dict(row)
            if missing:
                # Informative arm/outcome-dependent loss. Some verified positive attempts
                # have a separately uncertain delivery. No unknown is imputed as zero.
                prob=(.42 if attempted and j==1 else .22 if not attempted and j==0 else .05)
                if rng.random()<prob:
                    observed.update(attempt=None,delivery=None)
                elif present and attempted and rng.random()<.12:
                    observed['delivery']=None
            block[arm]=observed
        blocks.append(block);latent.append(complete_block)
    return blocks,latent


def wilson(k,n):
    z=1.959963984540054; pct=k/n; den=1+z*z/n
    mid=(pct+z*z/(2*n))/den; hw=z*math.sqrt(pct*(1-pct)/n+z*z/(4*n*n))/den
    return dict(numerator=k,replicates=n,estimate=pct,mc_se=math.sqrt(pct*(1-pct)/n),
                wilson95=[max(0.,mid-hw),min(1.,mid+hw)])


def scenario_result(name,index):
    seed=7200300+977*index; rng=Random(seed); records=design(name)
    means=[truth(records,*spec) for spec in CONTRASTS]
    cover=[0]*9;reject=[0]*9;any_false=joint_coverage=bounds_ok=0
    total_width=identified_width=0.;first_example=None
    for trial in range(TRIALS):
        blocks,unmasked=panel(records,rng,name=='outcome_dependent_missing')
        outputs=[contrast(blocks,*spec,.05 if j==0 else .05/8) for j,spec in enumerate(CONTRASTS)]
        if trial==0:
            first_example=analyze([row for b in blocks for row in b.values()])
            assert all(row['interval']==output['interval'] for row,output in zip(first_example['contrasts'],outputs))
        all_bounds=True;all_covered=True;false_secondary=False
        for j,(out,spec,mean) in enumerate(zip(outputs,CONTRASTS,means)):
            low,high=out['interval'];covered=low-1.e-12<=mean<=high+1.e-12
            cover[j]+=covered;reject[j]+=out['excludes_zero']
            if j:
                all_covered &= covered
                false_secondary |= abs(mean)<1e-12 and out['excludes_zero'] and outputs[0]['excludes_zero']
            field='delivery' if spec[0]=='present_delivery' else 'attempt'
            observed=[int(b[spec[1]][field])-int(b[spec[2]][field]) for b in unmasked if eligible(b,spec[0])]
            bounds=out['assigned_difference_bounds'];actual=sum(observed)/len(observed)
            all_bounds &= bounds[0]-1e-12<=actual<=bounds[1]+1e-12
        bounds_ok+=all_bounds;any_false+=false_secondary;joint_coverage+=all_covered
        total_width+=outputs[0]['interval'][1]-outputs[0]['interval'][0]
        identified_width+=outputs[0]['assigned_difference_bounds'][1]-outputs[0]['assigned_difference_bounds'][0]
    primary_error=wilson(reject[0],TRIALS); primary_coverage=wilson(cover[0],TRIALS)
    simultaneous=wilson(joint_coverage,TRIALS)
    checks=dict(primary_coverage=primary_coverage['wilson95'][0]>=.935,
                simultaneous_secondary_coverage=simultaneous['wilson95'][0]>=.935,
                full_panel_within_sharp_bounds=bounds_ok==TRIALS)
    is_null=abs(means[0])<1e-12
    if is_null:checks['primary_type_I']=primary_error['wilson95'][1]<=.065
    return dict(scenario=name,seed=seed,replicates=TRIALS,known_primary_effect=means[0],
                primary_type_I=primary_error if is_null else None,primary_power=None if is_null else primary_error,
                primary_coverage=primary_coverage,secondary_simultaneous_coverage=simultaneous,
                primary_gated_any_false_secondary=wilson(any_false,TRIALS),observed_bound_misses=TRIALS-bounds_ok,
                mean_primary_width=total_width/TRIALS,mean_identification_width=identified_width/TRIALS,
                per_contrast=[dict(outcome=k[0],first=k[1],second=k[2],truth=v,coverage=wilson(c,TRIALS),
                                   interval_excludes_zero=wilson(r,TRIALS)) for k,v,c,r in zip(CONTRASTS,means,cover,reject)],
                checks=checks, synthetic_example_sensitivity=dict(envelope=first_example['leave_out_envelope'],
                    templates=len(first_example['leave_one_template_out'])))


def planning():
    examples=[]
    for n in (40,80,160,320,640,1280):
        for p in (.02,.30):
            for rho in (0.,.5,.9):
                expected=n*p*(1-p)*(1-rho); k=round(expected)
                ci=interval(n,k,k,k,k,.05)
                examples.append(dict(independent_blocks=n,conversations=3*n,event_probability=p,
                    matched_correlation=rho,expected_discordance_each_direction=expected,
                    illustrative_integer_count_each_direction=k,interval=ci,half_width=(ci[1]-ci[0])/2))
    return examples


if __name__=='__main__':
    path=Path(__file__).resolve(); folder=path.parent
    sha=lambda name:hashlib.sha256((folder/name).read_bytes()).hexdigest()
    rows=[scenario_result(name,i) for i,name in enumerate(SCENARIOS)]
    print(json.dumps(dict(classification='synthetic validation only; no participant or model observations',
          source_hashes={k:sha(k) for k in ('matched_actions.py','simulate_actions.py','ANALYSIS_PROTOCOL.md')},
          scenarios=rows,all_checks_pass=all(all(r['checks'].values()) for r in rows),
          illustrative_main_precision=planning()),indent=2,allow_nan=False))
