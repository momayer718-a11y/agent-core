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
