"""Post hoc identifiability tests on existing samples only."""
from check import lock,ops,errors,rows
from itertools import product
lookup=[]
for i in range(2):
    lookup.append([[],{k:int(sum(int(r[k][i]) for r in lock['train'])>2) for k in ops}])
assert errors(lookup)==errors(lock['pred']['world'])
print('lookup',errors(lookup))
for i in range(2):
    tied=0
    for suffix in product('ab',repeat=4):
        members=['C','S'+'ab'[i]]+[k+s for k,s in zip('MTRE',suffix)]
        pred={k:int(bool(set(v.split())&set(members)) and lookup[i][1][k]) for k,v in ops.items()}
        tied+=int(pred==lock['pred']['world'][i][1])
    print('same predictions',i,tied)
    assert tied==16
for k in ['moveM','moveT','cutA','cutB']:
    print(k,'silent',[s for s,r in rows.items() if r[k]==r['base']])
assert all(r['lossC']==r['dry']==r['block'] for r in rows.values())
assert all(r['freeze']==r['renewFreeze'] for r in rows.values())
print('distinct paired outputs',len({tuple(r['base']) for r in rows.values()}))
from rig import run
def stimulus(s):
    tr=run(s)[1]
    return tuple(tr[0][0]+sum([t[2] for t in tr],[]))
training={stimulus(s) for s in range(1,5)}
print('unique stimuli',len(set(stimulus(int(s)) for s in rows)))
print('repeat training',[s for s in rows if stimulus(int(s)) in training])
