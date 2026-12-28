"""Read-only replay plus a separate coordinate implementation."""
import csv
from collections import Counter
from pathlib import Path
from random import Random
from run import generate

if not __debug__:
    raise RuntimeError('Run without optimization')

def rows(name):
    with Path(name+'.csv').open() as f:
        yield from csv.DictReader(f)


def trace(board, side, x):
    u,v,dx,dy = dict(W=(0,2,1,0),N=(2,0,0,1),
                     E=(4,2,-1,0),S=(2,4,0,-1))[side]
    bits = dict(zip('abc',map(int,format(x,'03b'))))
    bits['m'] = int(sum(bits.values()) >= 2)
    path = []
    seen = set()
    while 0 <= u < 5 and 0 <= v < 5:
        state = u,v,dx,dy
        assert state not in seen
        seen.add(state)
        k = v*5+u
        path.append(k)
        g = board[k]
        if g != '.':
            right = g == 'R' if g in 'LR' else bits[g.lower()] != g.isupper()
            dx,dy = (-dy,dx) if right else (dy,-dx)
        u,v = u+dx,v+dy
    return str(int(u==5 or v==5)),path


def inspect(b,side='W'):
    y, paths = zip(*(trace(b,side,i) for i in range(8)))
    return ''.join(y),list(map(len,paths)),[sum(b[k] in 'Mm' for k in p) for p in paths]


def main():
    for name, data in generate().items():
        assert Path(name).read_bytes() == data.encode(),name
    goal = ''.join(str(int(x.bit_count()>=2)) for x in range(8))
    finals, last, split, other = {},{},Counter(),[]
    boards = list(rows('boards'))
    ports = list(rows('ports'))
    assert len(boards)==1088 and len(ports)==320
    for row in boards:
        b = row['board']
        seed,fee,t = (int(row[k]) for k in ('seed','fee','trial'))
        key = seed,fee
        y,s,r = inspect(b)
        hits = sum(a==z for a,z in zip(y,goal))
        score = 100*hits-sum(s)-fee*sum(r)
        assert (hits,sum(r),score)==tuple(int(row[k]) for k in ('hits','reads','score'))
        assert score >= last.get(key,-100000)
        last[key] = score
        if t==4096:
            finals[key]=b
    assert len(finals)==64
    counts = {0:Counter(),12:Counter()}
    winners = {0:set(),12:set()}
    for row in ports:
        seed,fee = int(row['seed']),int(row['fee'])
        side = row['port']
        b = finals[seed,fee]
        if side=='cut':
            b = b.replace('m','.').replace('M','.')
        y,s,r = inspect(b,'W' if side=='cut' else side)
        assert y==row['output']
        assert [s,r]==[list(map(int,row[k].split(':'))) for k in ('steps','reads')]
        if side=='W':
            assert y==goal
            counts[fee][sum(r)]+=1
            if not sum(r):
                winners[fee].add(seed)
            if fee and sum(r)==4:
                split[''.join(map(str,r))]+=1
        elif side=='cut':
            assert (y==goal)==(seed in winners[fee])
        elif not sum(r) and y not in (goal,goal[::-1]) and all(
                any(y[i]!=y[i^bit] for i in range(8)) for bit in (1,2,4)):
            other.append((seed,fee,side,y))
    mixes = list(rows('shuffle'))
    assert {int(row['seed']) for row in mixes}==winners[12]
    for row in mixes:
        seed = int(row['seed'])
        draw = Random(seed+100000)
        b = finals[seed,12]
        results = ''
        for _ in range(128):
            idx = [i for i in range(25) if i != 10]
            draw.shuffle(idx)
            idx.insert(10,10)
            y,_,r = inspect(''.join(b[i] for i in idx))
            results += str(int(y==goal and not any(r)))
        assert results==row['outcomes'] and results.count('1')==int(row['successes'])
    print('OK',len(boards),len(ports),len(mixes),sum(int(r['successes']) for r in mixes))
    print(counts,split,other)
    print('M inventory',sorted(finals[i,12].lower().count('m') for i in winners[12]))


if __name__=='__main__':
    main()
