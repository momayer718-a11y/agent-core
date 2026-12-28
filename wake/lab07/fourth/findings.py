"""Compact audit table of the descriptive results. No new visitor seats."""
from collections import Counter
from itertools import product
from basin import SIDES, other


def derive(records,moves,checks,groups):
    choices=[(r,c) for r,c in zip(records,checks,strict=True) if r['invest']]
    predictors={}
    for key in ['count_pick','fee_pick']:
        predictors[key]={}
        for tie in SIDES:
            guesses=[c['start'][key] or tie for r,c in choices]
            predictors[key][tie]=dict(guesses=''.join(guesses),matches=sum(
                g==r['invest'] for g,(r,c) in zip(guesses,choices)))
    cuts=[]
    for g in groups:
        if g['wave']>3:
            continue
        d=records[g['slots']['D']-1]
        old=records[g['parent']-1]
        s=d['rich']
        entry_d=g['arms']['D']
        scoreline=[g['before']['cost'][0],entry_d['cost0'][0],entry_d['cost1'][0]]
        c=dict(wave=g['wave'],seed=g['seed'],parent=g['parent'],D=d['slot'],Q=entry_d['Q'],
               cost=scoreline,shot=g['target'],sham=g['sham'],unseen=entry_d['unseen'],
               prior_form=g['form'][0],next_form=g['form'][1],fresh=g['restored'],
               early=g['pre'],used=d['used'],changed_shape=g['different'])
        if g['restored']:
            # Recompute old-form feasibility by assigning one stack per surviving location.
            assert scoreline[-1]==6
            sites=[i for i in range(1,8) if i not in d['start']['off']]
            found=False
            for layout in product(sites,repeat=len(old['form'])):
                if len(set(layout))!=len(layout):
                    continue
                if sum(2*x-int(b) for x,col in zip(layout,old['form']) for b in col)==d['load']:
                    found=True
                    break
            assert found==(g['old_form_can_match'] is not None)
            c['old_exact']=found
        cuts.append(c)
    controls={}
    for field in ['same_mask','without_edits','reset_rest']:
        pairs=[(c[field]['score'],r['score']) for c,r in zip(checks,records)]
        controls[field]=dict(lower=sum(x<y for x,y in pairs),same=sum(x==y for x,y in pairs),
                             higher=sum(x>y for x,y in pairs),any_refused=sum(bool(c[field]['refused']) for c in checks))
    stranded=[r['slot'] for r in records if r['sends'] and r['sends'][0]!=r['rich']]
    command_counts=dict(Counter(a[0] for m in moves for a in m['calls']))
    return dict(cuts=cuts,predictors=predictors,slots=[r['slot'] for r,c in choices],
                directions=''.join(r['invest'] for r,c in choices),wrong_haul=stranded,
                counters=controls,command_counts=command_counts,
                forced_shape=sum(c['changed_shape'] and not c['old_exact'] for c in cuts))
