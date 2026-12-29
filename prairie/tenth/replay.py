"""Separate transient opportunities from rematches after exact recurrence."""
from collections import Counter
from world import read, emit, contact, step, follow, mutual, canonical, fault, arcs, score
import sys

BASE = 'id batch life ring seed target phase'
SUMMARY = BASE+' period stable returned phase_shift exact_at opportunities position local timed'
RETRY = BASE+' delay position age_equal together altered code dry rewet stable verdict'


def original(row):
    life, target = int(row['life']), int(row['target'])
    _, start = contact(int(row['seed']), life, int(row['heavy']), int(row['light']),
                       int(row['hit']), target)
    prefix, ring = follow(start, life)
    assert len(ring) == int(row['period']) and mutual(ring, life, target) == 'R'
    assert all(s[2][target] for s in prefix)
    ring = canonical(ring)
    i = int(row['phase'])
    ring = ring[i:]+ring[:i]
    result, front, after = fault(ring[0], life, target)
    assert result == ('R', int(row['dry']), int(row['rewet']), int(row['permanent']))
    assert canonical(after) == canonical(ring) and len(front)==int(row['prefix'])
    normal = set(arcs(ring+ring[:1]))
    path = [ring[0]]+(front+after+after[:1])[:1+result[2]]
    assert next(t for t,e in enumerate(arcs(path)) if e not in normal)==int(row['firstnew'])
    return life, target, ring, result, front, after


def run():
    firsts, seconds = [], []
    for j, r in enumerate(read('source.csv'),1):
        tag = (j, *(r[k] for k in BASE.split()[1:]))
        life, target, base, first, front, after = original(r)
        p = len(base)
        back = len(front)+1
        again = back+after.index(base[0])
        assert fault(after[again-back],life,target) == (first,front,after)
        n = pos = local = timed = 0
        for dt in range(first[-1]+1, back):
            s = front[dt-1]
            if step(s, life)[1] != target:
                continue
            same = s[:2] == base[0][:2]
            thick = s[2][target] == base[0][2][target]
            clock = dt % p == 0
            changes = sum(a != b for a,b in zip(s[2],base[0][2]))
            res = fault(s,life,target)[0]
            n += 1
            pos += same
            local += same and thick
            timed += same and thick and clock
            seconds.append((*tag,dt,int(same),int(thick),int(clock),changes,*res,
                            score(first,res) if same and thick else '-'))
        firsts.append((*tag,p,first[-1],back,(-again)%p,again,n,pos,local,timed))
    return firsts, seconds


if __name__ == '__main__':
    a,b = run()
    writing = sys.argv[1:]==['--write']
    emit('first.csv',SUMMARY,a,writing)
    emit('second.csv',RETRY,b,writing)
    for k in ('1','2'):
        c = [x for x in a if x[1]==k]
        print(k,len(c),Counter(x[-6] for x in c),[sum(r[i] for r in c) for i in [-4,-3,-2,-1]])
        print(Counter((x[10],x[-1]) for x in b if x[1]==k))
