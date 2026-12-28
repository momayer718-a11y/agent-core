"""Deterministic trajectories and paired interventions."""
from itertools import combinations
from random import Random
import json

def block(i, phase):
    y, x = divmod(i, 16)
    return ((y-phase)%16//2, (x-phase)%16//2)

def step(state, phase):
    cells = {}
    for i in state:
        cells.setdefault(block(i, phase), []).append(i)
    out = {}
    for (y,x), group in cells.items():
        for i in group:
            j = i
            if len(group) == 1:
                j = (4*y+2*phase+1-i//16)%16*16 + (4*x+2*phase+1-i%16)%16
            out[j] = state[i]
    assert len(state) == len(out)
    return out

def walk(points, n):
    state = {i:i for i in points}
    yield state
    for t in range(n):
        state = step(state, t%2)
        yield state

def pack(state):
    return f'{sum(1<<i for i in state):064x}'

def trial(seed):
    rng = Random(seed)
    start = [i for i in range(256) if rng.random()<0.12]
    history = list(walk(start,14))
    base = sorted(history[8])
    singles = [[pack(s) for s in list(walk(set(base)-{i},6))[2::2]] for i in base]
    doubles = [pack(list(walk(set(base)-set(pair),6))[-1]) for pair in combinations(base,2)]
    return dict(seed=seed, history=list(map(pack,history)), singles=singles, doubles=doubles)

def encode(row):
    return json.dumps(row,separators=(',',':'))+'\n'

if __name__ == '__main__':
    for seed in range(19001,19049):
        print(encode(trial(seed)), end='')
