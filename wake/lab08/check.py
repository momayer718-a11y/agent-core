"""v1, canonical order target then other. T/O stand for target/other."""
from itertools import product
from statistics import mean
paths=[''.join(x) for x in product('TO',repeat=3)]
def start(seed):
    return (10 if seed==31 else 11,8)
def walk(state,path):
    assert path in paths
    traces=[]
    for a in path:
        i='TO'.index(a)
        before=state
        state=tuple(max(4,x-2*(i==j)) for j,x in enumerate(state))
        traces.append((before[i],state))
    return traces
def advantage(state):
    return state[1]-state[0]
def expense(state,path):
    return sum(c for c,_ in walk(state,path))
def loss(state,path):
    return expense(state,path)-min(expense(state,p) for p in paths)
def mechanical(seed):
    return [advantage(walk(start(seed),p)[-1][1]) for p in paths]
if __name__=='__main__':
    for seed in (31,72):
        m=mechanical(seed)
        print(seed,paths,m,mean(m),mean(x-y for x in m for y in m))
    assert walk(start(31),'TTT')==[(10,(8,8)),(8,(6,8)),(6,(4,8))]
    assert advantage(walk(start(72),'TOO')[-1][1])<0
    for bad in ('','TT','TTTT','T?O'):
        try: walk(start(31),bad)
        except AssertionError: continue
        raise ValueError(bad)

import json
from pathlib import Path
base=Path(__file__).parent
def audit(rows,emit=print):
    data={x['cell']:x for x in rows}
    assert len(data)==len(rows)==16
    for s in (31,72):
        deltas=[]
        for arm in 'FN':
            key=str(s)+arm
            u=start(s)
            end={}
            for branch in ('','W','B','D'):
                r=data[key+branch]
                p=r['path']
                v=u if branch in ('','B') else end['']
                # Independent closed form, including the unvisited side.
                states=[[max(4,v[i]-2*p[:k].count(a)) for i,a in enumerate('TO')] for k in range(4)]
                assert states[1:]==r['both'] and r['deny']==0
                assert [states[k]['TO'.index(a)] for k,a in enumerate(p)]==r['cost']
                assert walk(v,p)==list(zip(r['cost'],map(tuple,r['both'])))
                end[branch]=tuple(states[-1])
                emit(key+branch,p,'gain',-sum(r['cost']),'loss',loss(v,p),'change',advantage(end[branch])-advantage(v))
                assert p==('OOO' if branch else 'TOO')
            assert end['W']==end['D']==end['']
            deltas.append(advantage(end[''])-advantage(u))
        diff=deltas[0]-deltas[1]
        m=mechanical(s)
        print(s,'changes',deltas,'diff',diff,'mechanical >= diff',sum(x-y>=diff for x in m for y in m),'/64')
        assert diff==0 and deltas==[-2,-2]
if __name__=='__main__':
    rows=list(map(json.loads,(base/'visits.jsonl').read_text().splitlines()))
    audit(rows)
    for bad in (rows[:-1],rows[:-1]+rows[:1],[dict(rows[0],both=[[8,99]]*3)]+rows[1:]):
        try: audit(bad,lambda *args:None)
        except AssertionError: continue
        raise ValueError('negative control passed')
