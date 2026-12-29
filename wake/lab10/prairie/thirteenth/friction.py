"""Experiment 2. A friction brake on the relative shaft."""
from collections import Counter
from csv import DictReader
from functools import lru_cache, partial
from pathlib import Path
from hoist import F, FIELDS, KEY, grid, save, simulate, tab


@lru_cache(maxsize=1024)
def resisted(brake,m,b,c,load,right):
    # Select the torque that would give equal speeds, then cap it at breakaway.
    demands = [F(b)]*m
    demands[0] += load+c
    demands[right] += c
    transfer = min(brake, (demands[0]-demands[right])/2)
    demands[right] += transfer
    demands[0] -= transfer
    return tuple(1/d for d in demands), transfer


def build():
    rows = {z:[KEY+FIELDS] for z in (1,2,4)}
    counts = Counter()
    same_work = {}
    with Path('first_cargo.csv').open() as src:
        for case, reference in zip(grid(), DictReader(src), strict=True):
            assert case == tuple(int(reference[f]) for f in KEY)
            m,j,b,c,w,h,g,q = case
            old = int(reference['right_stops'])
            for z in (1,2,4):
                brake = F(z,2)
                data = simulate(case,'cargo',partial(resisted,brake))
                if data is None:
                    rows[z].append((*case,*(['']*len(FIELDS))))
                    counts[z,int(j>0),old,'cut',0,0] += 1
                    continue
                rows[z].append((*case,*data))
                start,top,k,i,r,t,near,aid,shoe,remote,loss,heat,v,stop,segments = data
                assert near == w*h and remote > 0 and v > 0
                assert stop == (i == j) and not start and top == k <= j
                theory = min(j,int(F(q,4)+h*max(0,w-2*brake)/(b+c+brake)))
                counts[z,int(j>0),old,stop,int(heat == 0),int(theory == k)] += 1
                group = m,j,b,c,g,q,z,w*h
                sample = w,h,k,stop
                if group not in same_work:
                    same_work[group] = [sample,sample]
                same_work[group][1] = sample
    pairs = [['m','j','b','C','g','q4','F2','work','light','long','steps1','held1',
              'heavy','short','steps2','held2']]
    totals = Counter()
    for key,(lo,hi) in sorted(same_work.items()):
        if lo != hi:
            pairs.append((*key,*lo,*hi))
            totals[key[-2],int(key[1]!=0),lo[-1],hi[-1]] += 1
    out = {'drag'+str(z)+'.csv':tab(data) for z,data in rows.items()}
    out['drag.csv'] = tab([['F2','started_wrong','was_right','now_right','no_heat','prediction','count'],
                           *[(*k,v) for k,v in sorted(counts.items())]])
    out['extremes.csv'] = tab(pairs)
    out['extremes_count.csv'] = tab([['F2','started_wrong','light_held','heavy_held','count'],
                                     *[(*k,v) for k,v in sorted(totals.items())]])
    return out


if __name__ == '__main__':
    save(build())
