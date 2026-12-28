"""Cross-arm decisions, candidate failures, and same-lineage counts."""
from collections import Counter
from itertools import combinations
from basin import SEEDS, LOADS, bare, geology, other, schedule, shape
from calibration import bounds
from controls import equal_shape, fixed, middle


def triplet(lock,records,moves,checks):
    seed,wave,rich,load=[lock[x] for x in ('seed','wave','rich','load')]
    members={x['arm']:x for x in records if x['wave']==wave and x['seed']==seed}
    arms='ISD' if wave<4 else 'FZW'
    assert set(members)==set(arms)
    before=lock['before']
    old=records[lock['parent']-1]
    neutral=bare(before['off'])
    out=dict(seed=seed,wave=wave,parent=lock['parent'],rich=rich,load=load,
             untried=geology(seed)[1][wave:],before=middle(before,rich,load),
             slots={a:members[a]['slot'] for a in arms})
    pos=[x-8 for x in out['untried']]
    items={}
    for arm in arms:
        r=members[arm]
        j=r['slot']-1
        c=checks[j]
        first=r['first']
        edits_to_exact=c['start']['to_exact'][int(r['rich']=='R')]
        items[arm]=dict(
            Q=[out['before']['Q'],r['initial']['Q'],r['final']['Q']],
            unseen=[sum(q['hits'][k] for k in pos) for q in
                    (old['final'],r['initial'],r['final'])],
            first_test=first[1] if first and first[0]=='test' else None,
            invest=r['invest'],first_haul=r['sends'][:1] or None, score=r['score'],
            count=c['start']['count_pick'], cheap=c['start']['fee_pick'],
            clean=bounds(r['start']['off'],load),exact_edits=edits_to_exact,
            can54=(edits_to_exact is not None),
            test_can54=(edits_to_exact is not None and edits_to_exact<=2),
            cost0=r['cost0'],cost1=r['cost1'],
            fixed_across={k:fixed(members[k]['start'],members[k],moves[j]['calls']) for k in arms})
    out['arms']=items
    if wave==4:
        x,y,z=(items[a] for a in 'FWZ')
        assert members['F']['start']==members['W']['start']==before
        assert members['Z']['start']==neutral
        out['old_wrong']=y['invest']==rich
        out['old_pair']=bool(x['Q'][1]==5 and x['invest']==y['invest']==rich)
        out['opposite_blank']=bool(out['old_pair'] and z['invest']==other(rich))
        out['strict']=bool(out['opposite_blank'] and x['count']!=rich and y['count']!=rich)
        return out
    x,y,z=(items[a] for a in 'ISD')
    d=members['D']
    valid=bool(lock['target'] and x['Q'][1]==5 and z['Q'][1]==0 and z['cost0'][0]>x['cost0'][0])
    restored=valid and d['fresh']
    out.update(target=lock['target'],sham=lock['sham'],valid=valid,
               overlap=sorted(set(lock['target']).intersection(lock['sham'])),
               displaced=[sum(lock[a]['displaced']) for a in 'DS'],
               collateral=bool(valid and y['Q'][1]<5),restored=restored,
               pre=bool(restored and d['early']),form=[old['form'],d['form']],
               different=bool(restored and d['form']!=old['form']),
               old_form_can_match=equal_shape(old['form'],d['start']['off'],load,d['cost1'][0]-6),
               strict=bool(valid and y['Q'][1]==5 and x['invest']==y['invest']==rich
                           and z['invest']==other(rich) and x['count']!=rich and y['count']!=rich))
    return out
