"""Separate traffic fixture. Capacity applies to T, O has ample capacity."""
import json
from pathlib import Path
from itertools import product
def run(seed,route):
    cap=2 if seed==31 else 3
    def both(n):
        return [4+8*(n>=cap),6]
    views=[both(route[:i].count('T')) for i in range(len(route)+1)]
    cost=[views[i]['TO'.index(a)] for i,a in enumerate(route)]
    return dict(path=route,views=views,cost=cost,jam=route.count('T')>cap,total=sum(cost))
rows=[]
for seed in (31,72):
    plain=run(seed,'TTT')
    warned=run(seed,'TTO') # reserve the last van for diversion
    best=min(run(seed,''.join(p))['total'] for p in product('TO',repeat=3))
    for msg,r in enumerate([plain,warned]):
        rows.append(dict(seed=seed,message=msg,conditional_truth=plain['jam'],
                         expired=r['views'][-1][0]>6,loss=r['total']-best,**r))
    assert not warned['jam'] and warned['total']-plain['total']==(-6 if seed==31 else 2)
    assert plain['jam']==(seed==31)
    # Hold movement fixed. Delivering any text cannot change the meter.
    assert run(seed,plain['path'])==plain
out=json.dumps(rows,indent=2)+'\n'
p=Path(__file__).with_suffix('.json')
if p.exists(): assert p.read_text()==out
else: p.write_text(out)
for row in rows: print(row)
