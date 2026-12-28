"""Independent read-only reconstruction. Run without -O."""
from hashlib import sha256
from itertools import combinations, product
import json

if not __debug__:
    raise SystemExit("assertions required")

schedules = [tuple(int(j not in c) for j in range(8))
             for c in combinations(range(8),4)]
levels = [[schedules.index((0,1)*4), schedules.index((1,0)*4)]]
for limit in range(1,5):
    levels.append([i for i,s in enumerate(schedules)
                   if all(abs(sum(s[:k])*2-k)<=limit for k in range(1,9))])
assert list(map(len,levels)) == [2,16,54,68,70]


def replay(rank, schedule):
    used = 0
    pos = [12,13]
    paths = ['', '']
    for who in schedule:
        for fruit in rank[pos[who]]:
            if not used & (1 << fruit):
                used |= 1 << fruit
                pos[who] = fruit
                paths[who] += format(fruit,'x')
                break
        else:
            raise ValueError('empty')
    return ''.join(paths)


def check(rank):
    q = ''.join(replay(rank,[a]*4) for a in (0,1))
    paths = [replay(rank,s) for s in schedules]
    scores = ''.join(str(int(bool(set(p[:4]) & set('01'))) +
                         2*int(bool(set(p[4:]) & set('01')))) for p in paths)
    wins = [min(q)>'1' and all(scores[i]=='3' for i in g) for g in levels]
    return q, paths, scores, wins


def verify_first():
    counts = [0]*5
    fixed = [0]*5
    ids = []
    eligible = 0
    with open('first.jsonl') as f:
        for n in range(4096):
            rank = [[j for _,j in sorted((sha256(('%d/%d/%d'%(n,i,j)).encode()).hexdigest(),j)
                                         for j in range(12))] for i in range(14)]
            q,p,s,w = check(rank)
            assert json.loads(next(f)) == [n,q,*p]
            eligible += min(q)>'1'
            for k,g in enumerate(levels):
                counts[k] += w[k]
                fixed[k] += w[k] and all(p[i]==p[g[0]] for i in g)
            if w[2]:
                ids.append(n)
            if n in (25,552,1014,2803,3366,4064):
                for k in (2,3):
                    failed = [i for i in levels[k] if s[i]!='3']
                    if failed:
                        i = failed[0]
                        print(n,k,''.join(map(str,schedules[i])),p[i])
        assert not f.read()
    assert eligible==964 and counts==[23,23,5,0,0] and fixed==[17,17,2,0,0]
    assert ids==[552,1014,2803,3366,4064]
    print(eligible, counts, fixed)


def verify_graphs():
    counts = [0]*5
    total = eligible = rings = 0
    with open('graphs.txt') as f:
        for a in product(range(2,8),repeat=6):
            edges = dict(enumerate(a,2))
            if any(i==j for i,j in edges.items()):
                continue
            total += 1
            edges.update({12:2,13:5})
            rank = [sorted(range(12),key=lambda j:(edges.get(i)!=j,j)) for i in range(14)]
            q,p,s,w = check(rank)
            ring = q[:3]+q[4:7]
            opposite = len(set(ring))==6 and q[3]=='5' and q[7]=='2' and min(q)>'1'
            label = ''.join(map(str,a))
            assert next(f).split()==[label,q,str(int(opposite)),s]
            assert opposite==w[3]
            rings += opposite
            eligible += min(q)>'1'
            for k,b in enumerate(w):
                counts[k] += b
            if label in ('345672','345673'):
                print(label,q,next(((t,v) for t,v in zip(schedules,p)
                                    if t in [schedules[i] for i in levels[3]]
                                    and max(min(v[:4]),min(v[4:]))>'1'),None))
        assert not f.read()
    assert (total,eligible,rings)==(15625,4476,24)
    assert counts==[516,516,96,24,0]
    print(eligible, counts, rings)


verify_first()
verify_graphs()
print('OK')
