"""Supplementary deletion checks for all islands, plus comparisons to fixed decisions."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

from . import metrics, world


def comparisons(h,d,r,role):
    pair=[]
    counts=Counter()
    cases=[]
    for i in world.ISLES:
        active=metrics.activation(h,d,i,role)
        row=[r[role,i,j] for j in world.PLATES]
        values=[a['score'] for a in row]
        pair.append((active,values))
        k=len(active)
        if not k:
            counts['silent']+=1
            continue
        best=sum(sorted(values,reverse=True)[:k])
        worst=sum(sorted(values)[:k])
        net=sum(values[p] for p in active)
        expected=sum(values)*k/4
        counts['best_available']+=best
        counts['best_set']+=int(net==best)
        counts['unique_best_set']+=int(net==best and sum(sum(v)==best for v in combinations(values,k))==1)
        counts['worst_set']+=int(net==worst)
        counts['all_tied']+=int(max(values)==min(values))
        counts['majority_open']+=int(k>1)
        counts['on_real_axis']+=int(0 in active)
        counts['on_presence_axis']+=int(3 in active)
        counts['better']+=int(net>expected)
        counts['worse']+=int(net<expected)
        counts['equal']+=int(net==expected)
        counts['activated']+=k
        counts['actual']+=net
        counts['has_any']+=1
        controls=[]
        for p in sorted(active):
            entry=row[p]
            native=entry['direct']
            score=entry['score']
            counts['lost_money']+=int(score<0)
            counts['benefits_over_direct']+=int(score>native)
            counts['hurts_vs_direct']+=int(score<native)
            counts['ties_direct']+=int(score==native)
            counts['slot_direct']+=native
            counts['native_or_invert_oracle']+=abs(native)
            counts['zero_fee_perfect']+=int(entry['paid']==0 and entry['hits']==8)
            counts['use_perfect']+=int(entry['pressed'] and entry['hits']==8)
            counts['sampled_despite_exact_slot']+=int(native==24 and entry['sample']>0)
            counts['original_exact_slot']+=int(native==24)
            controls.append([p,entry['choice'],score,native,entry['hits'],entry['sample']])
        cases.append([i+1,controls,expected,best])
    left_out=[]
    for i in world.ISLES:
        summary=metrics.exact_total(pair[:i]+pair[i+1:])
        left_out.append(dict(excluded=i+1,excess=summary['excess'],tail=summary['right_tail']))
    return dict(totals=dict(counts),cases=cases,leave_one_out=left_out)


def masks(h,d,r):
    # Conditional decomposition. Only the scoring rule changes here. These are
    # not choices the agents made once the prices themselves were changed.
    parts={}
    for kind in ('score','direct','hits','paid'):
        rows=[(world.original(h,d,i),[r['B',i,j][kind] for j in world.PLATES]) for i in world.ISLES]
        parts[kind]=metrics.exact_total(rows)
    return parts


def report(base):
    h,d,r=metrics.load_run(base)
    return dict(first=comparisons(h,d,r,'B'),second=comparisons(h,d,r,'C'),parts=masks(h,d,r))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
