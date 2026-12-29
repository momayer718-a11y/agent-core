"""Experiment 1. Matched paths and their work balances."""
from collections import Counter
from hoist import F, FIELDS, KEY, grid, save, simulate, tab

ARMS = ('empty','hook','cargo','balance','friction','fixed')


def build():
    rows = {arm:[KEY+FIELDS] for arm in ARMS}
    count, distance = Counter(), Counter()
    for case in grid():
        m,j,b,c,w,h,g,q = case
        theory = min(j,int(F(q,4)+F(w*h,b+c)))
        for arm in ARMS:
            result = simulate(case,arm)
            if result is None:
                rows[arm].append((*case,*(['']*len(FIELDS))))
                count[arm,int(j>0),'cut'] += 1
                continue
            rows[arm].append((*case,*result))
            start,top,k,i,r,t,near,aid,shoe,remote,loss,heat,v,stop,segments = result
            assert stop == (i == j)
            if start or top != k or k > j or remote <= 0 or v <= 0:
                label = 'invalid'
            elif stop:
                label = 'held'
            elif k:
                label = 'partial'
            else:
                label = 'still'
            count[arm,int(j>0),label] += 1
            if arm == 'cargo':
                distance[j,k,int(theory==k)] += 1
    out = {'first_'+arm+'.csv':tab(data) for arm,data in rows.items()}
    out['first.csv'] = tab([['arm','started_wrong','outcome','count'],
                            *[(*k,n) for k,n in sorted(count.items())]])
    out['distance.csv'] = tab([['required','traveled','matches_prediction','count'],
                               *[(*k,n) for k,n in sorted(distance.items())]])
    return out


if __name__ == '__main__':
    save(build())
