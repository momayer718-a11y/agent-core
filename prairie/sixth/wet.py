"""Two wet tiles, one untouched seam. Python 3.14, deterministic and offline."""
from collections import Counter
from functools import cache
from io import StringIO
from pathlib import Path
from random import Random
import csv
import sys

ROOT = Path(__file__).resolve().parent


def emit(name, data):
    path = ROOT / name
    if sys.argv[1:] == ['--write']:
        with path.open('xb') as sink:
            sink.write(data)
    elif sys.argv[1:]:
        raise SystemExit('No argument verifies. --write creates new files only.')
    if path.read_bytes() != data:
        raise ValueError(name + ' differs')
    print(name, len(data), 'bytes', flush=True)


def table(columns, rows):
    out = StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(columns.split())
    w.writerows(rows)
    return out.getvalue().encode()


def word(items):
    return ' '.join(map(str, items))


@cache
def neighbours(n):
    return tuple((r*n+(c+1)%n, ((r+1)%n)*n+c, r*n+(c-1)%n, ((r-1)%n)*n+c)
                 for r in range(n) for c in range(n))


def edge(a, b):
    return (a,b) if a < b else (b,a)


def make(n, k, seed, end, life):
    rng = Random(seed)
    adj = neighbours(n)
    pos = [rng.sample(range(n*n),k)]
    crossings = [set()]
    for _ in range(end):
        nxt = [adj[i][rng.randrange(4)] for i in pos[-1]]
        crossings.append({edge(a,b) for a,b in zip(pos[-1],nxt)})
        pos.append(nxt)
    wet = [set().union(*pos[max(0,t+1-life):t+1]) for t in range(end+1)]
    return pos, crossings, wet


def old_at(n, wet, crossings, t, life):
    steady = set.intersection(*wet[t-life:t+1])
    past = set.union(*crossings[:t+1])
    return sorted((a,b) for a in steady for b in neighbours(n)[a]
                  if a < b and b in steady and (a,b) not in past)


def episode(ab, wet, crossings, t, end):
    a,b = ab
    born = t
    while born > 0 and a in wet[born-1] and b in wet[born-1]:
        born -= 1
    stop = t+1
    while stop <= end and a in wet[stop] and b in wet[stop] and ab not in crossings[stop]:
        stop += 1
    return born,stop


def arrival(n, pos, wet, t, end, cuts, traces=None):
    adj = neighbours(n)
    live = {pos[t][0]}
    first = [-1]*(len(pos[t])-1)
    for s in range(t,end+1):
        if s > t:
            left = live & wet[s]
            blocked = {ab for ab,stop in cuts if s < stop}
            live = left | {b for a in left for b in adj[a]
                           if b in wet[s] and edge(a,b) not in blocked}
        if traces is not None:
            traces.append(live)
        for i,b in enumerate(pos[s][1:]):
            if first[i] == -1 and b in live:
                first[i] = s
    return first


def effects(before, after):
    assert all(a==b or (a!=-1 and (b>a or b==-1)) for a,b in zip(before,after))
    return tuple(sum(a>=0 and (b==-1 if loss else b>a) for a,b in zip(before,after))
                 for loss in (True,False))


def one(k, seed):
    n,life,t,end = 12,6,36,42
    pos, crossed, wet = make(n,k,seed,end,life)
    edges = old_at(n,wet,crossed,t,life)
    # Material controls. Freeze the last coating event at or before round 30.
    without = [set().union(*pos[max(0,s-life+1):min(s,t-life)+1])
               for s in range(t+1)]
    frozen = old_at(n,without,crossed,t,life)
    edge_wet = [set().union(*crossed[s-life+1:s+1]) for s in range(t-life,t+1)]
    used_only = set.intersection(*edge_wet) - set.union(*crossed[:t+1])
    assert not frozen and not used_only
    base = arrival(n,pos,wet,t,end,[])
    cuts = []
    records = []
    for ab in edges:
        born,stop = episode(ab,wet,crossed,t,end)
        assert born <= t-life
        cuts.append((ab,stop))
        solo = arrival(n,pos,wet,t,end,[cuts[-1]])
        loss,delay = effects(base,solo)
        records.append((seed,*ab,born,stop,loss,delay,word(solo)))
    all_cut = arrival(n,pos,wet,t,end,cuts)
    lost,late = effects(base,all_cut)
    crucial = sum(r[5]>0 for r in records)
    altered = sum(r[5]+r[6]>0 for r in records)
    assert not crucial or lost
    return (seed,k,len(edges),len(frozen),len(used_only),sum(x>=0 for x in base),
            lost,late,crucial,altered,word(base),word(all_cut)),records


def report():
    maps, singles = [],[]
    for k in (6,12,18,24):
        totals = Counter()
        for _ in range(512):
            row, records = one(k,160000+len(maps))
            maps.append(row)
            singles.extend(records)
            _,_,old,_,_,got,lost,late,crucial,altered,*_ = row
            totals.update(dict(old=old, with_old=bool(old), none_received=not got,
                               group_loss=lost>0, group_delay=not lost and late>0,
                               group_equal=bool(old) and lost+late==0, received=got,
                               lost=lost, crucial=crucial, single_loss=crucial>0,
                               only_delay=not crucial and altered>0))
        print(k,totals)
    emit('wet.csv',table('seed k seams no_renew edge_paint reached lost delayed decisive changed first sealed', maps))
    emit('cut.csv',table('seed a b born stop lost delayed first',singles))
    print(len(maps),'maps',len(singles),'individual cuts')
    print('First loss',next((r for r in singles if r[5]),None))


if __name__ == '__main__':
    report()
