"""Exploratory checks for orientation left behind after paired closures."""
from copy import deepcopy
from basin import bare, close, measure, other
from controls import clean_faces, fixed, middle
from calibration import bounds


def residual(rec,cmd):
    w=rec['start']
    s=rec['rich']
    t=other(s)
    assert rec['arm']=='D'
    def run(v):
        diagnostic=middle(v,s,rec['load'])
        steps=diagnostic['to_exact'][int(s=='R')]
        return dict(start=diagnostic,after_test_full=steps is not None and steps<=2,
                    fixed=fixed(v,rec,cmd))
    both=deepcopy(w)
    both[s][0]=both[s][0][::-1]
    both[t][0]=both[t][0][::-1]
    swap=deepcopy(w)
    if len(w[s][0])==len(w[t][0]):
        swap[s][0],swap[t][0]=swap[t][0],swap[s][0]
    else:
        swap=None
    switch=deepcopy(w)
    for x in (s,t):
        if len(switch[x][0])>=2:
            switch[x][0]=switch[x][0][:-2]+switch[x][0][-2:][::-1]
    depth=[]
    for x in (s,t):
        for i,b in enumerate(reversed(w[x][0]),1):
            if b=='1':
                v=deepcopy(w)
                stack=list(v[x][0])
                stack[-i]='0'
                v[x][0]=''.join(stack)
                depth.append(dict(side=x,depth=i,drop=run(v)))
    return dict(slot=rec['slot'],factual=run(w),no_faces=run(clean_faces(w)),
                reverse_entire=run(both),switch_top_pair=run(switch),
                opposite_rest=run(swap) if swap else None,each=depth,
                blank=bounds(w['off'],rec['load']))


def run_all(records,moves):
    return [residual(r,m['calls']) for r,m in zip(records,moves,strict=True) if r['arm']=='D']
