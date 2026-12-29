"""Take the 652 selected pairs. Delay the first transfer, or bypass processing.
A waste outlet can return the empty tray on the very same tick.
"""
import json
from pathlib import Path
from loop import queue, moves, shift


def chosen():
    for name in ('idle_a','idle_b','idle_c'):
        with Path(__file__).with_name(name+'.jsonl').open() as f:
            for record in map(json.loads,f):
                n = record['n']
                for k,d,h,r,T,w,_ in record['tests']:
                    yield n,k,d,h,r,T,w


def trace(n,k,d,h,r,T,board,J,discard):
    x, a, b = queue(n,k)
    pend = lever = 0
    cache, state, action, work = {}, [], [], []
    for t in range(200_000):
        key = (x,pend,a,b,lever,max(0,T-t),max(0,J+1-t))
        if key in cache:
            return state, action, work, cache[key]
        cache[key] = t
        state.append(key[:5])
        # Separate routes to position 2. Both need a vacant receiving place.
        head = t >= J and not (t == J and discard)
        short = t == J and discard
        go = moves(n,x,t >= T or t == 0,not head)
        if pend:
            go &= ~1
        waste = int(short and (x & 2) and not (x & 4))
        y = shift(n,x,go)
        if waste:
            y = (y & ~2) | 4
        if pend:
            y |= 2
        pend = int(t == 0 and board == 2)
        if pend:
            y &= ~2
        supply = go >> (n-1)
        hit = (go >> (d-1)) & 1
        route = (1 if lever else 2) if hit else 0
        action.append((go & 1, route, supply))
        work.append(((go >> 1) & 1, waste))
        a = h if route == 1 else max(0, a-1)
        b = h if route == 2 else max(0, b-1)
        lever = r if supply else max(0, lever-1)
        x = y
    raise RuntimeError('unresolved')


def signature(result):
    states, act, work, start = result
    v = list(zip(states[start:],act[start:],work[start:]))
    return min(v[i:]+v[:i] for i in range(len(v)))


def pair(n,k,d,h,r,T,board,J):
    base = trace(n,k,d,h,r,T,board,J,False)
    unused = trace(n,k,d,h,r,T,board,J,True)
    states, act, work, start = base
    if (states,act,start) != (unused[0],unused[1],unused[3]):
        raise ValueError('mechanical discrepancy')
    if (work[J] != (1,0) or unused[2][J] != (0,1) or
            work[:J]+work[J+1:] != unused[2][:J]+unused[2][J+1:]):
        raise ValueError('process discrepancy')
    if act[0][0] != 1 or any(v[0] for v in act[1:T]):
        raise ValueError('prop')
    cycle = act[start:]
    p = len(cycle)
    made = sum(v[0] for v in work[start:])
    visits = [t for t,v in enumerate(cycle) if v[1]]
    if made*n != p*k or made != len(visits):
        raise ValueError('wrong rate')
    up = [sum(s[i] > 0 for s in states[start:]) for i in (2,3)]
    sides = {v[1] for v in cycle if v[1]}
    mark = 'M' if len(sides) == 2 else 'AB'[min(sides)-1]
    if mark != 'M' and up[min(sides)-1] < p:
        mark = mark.lower()
    goods = [sum(v[0] for v in z[2][:T]) for z in (base,unused)]
    onset = [t for t,v in enumerate(act[:start]) if v[0]]
    notes = [J,goods,start,p,made,onset,visits,[cycle[t][1] for t in visits],up,mark]
    return notes, signature(base)


def survey():
    for n,k,d,h,r,T,w in chosen():
        data = []
        for board in (1,2):
            subset, previous = [], None
            for J in range(board,T+1):
                line, phase = pair(n,k,d,h,r,T,board,J)
                if J == T and previous != phase:
                    raise ValueError('last two transfers')
                previous = phase
                subset.append(line)
            if subset[0][-1] != w[board-1]:
                raise ValueError('history changed')
            data.append(subset)
        yield [n,k,d,h,r,T,w,data]


if __name__ == '__main__':
    for item in survey():
        print(json.dumps(item,separators=(',',':')))
