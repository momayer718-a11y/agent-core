"""Forward probability flow for two oscillators, including the no-parcel mass."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
from heapq import heappop,heappush

from separate import BASE,advance,held,pulse,read,number,clear

INITIAL = (0,BASE)


def distribution(r):
    # Start with independent pairs, then add weight on copied inputs.
    law = Counter({(i,j):int(2-2*r) for i in range(4) for j in range(4)})
    for j in range(4):
        law[j,j] += int(8*r)
    assert sum(law.values())==32
    return [(i,j,n) for (i,j),n in law.items() if n]


@cache
def remote(q,j,d):
    past,s = q
    if past:
        return min(past+1,d+1),BASE
    z,_ = advance(s,1,pulse(j,0,1),3,9,1)
    return (1,BASE) if z[3]==9 else (0,z)


@cache
def move(q,i,phase,m,k,d):
    past,z = q
    cam = 1 if past==0 else -1
    shaft = -1 if past>d else 1
    state,_ = advance(z,cam,pulse(i,m,shaft,phase),3,k,1)
    return min(past+int(state[3]==k),d+1),state


def rank(state,d,m):
    # Each clock stage can only advance. Within one stage each pulse
    # pushes a rod towards a fixed end and accumulated weight cannot fall.
    (ext,r),*devices = state
    score = number(r[0])+number(r[1])+r[3]
    phase = -1 if ext>d else 1
    turns = ext
    for past,z in devices:
        turns += past
        cam = -1 if past else 1
        shaft = -1 if past>d else 1
        score += z[3]+cam*(shaft*number(z[m])+phase*number(z[1-m]))
    return turns,score


def inspect(keys,m,d,r):
    start = (INITIAL,)*(len(keys)+1)
    prior = {start:[F(1,2),F(1,2)]}
    queue = [(rank(start,d,m),start)]
    orders = distribution(r)
    only_local = [(i,0,8) for i in range(4)]
    totals = Counter()
    size = 0
    while queue:
        position,state = heappop(queue)
        chance,dry = prior.pop(state)
        size += 1
        outer,*devices = state
        y = outer[0]
        x = devices[0][0]
        phase = -1 if y>d else 1
        gap = (x>d)!=(y>d)
        transitions = {}
        for i,j,weight in orders if not y else only_local:
            updated = tuple(move(z,i,phase,m,k,d) for z,k in zip(devices,keys))
            dest = (remote(outer,j,d),*updated)
            bucket = transitions.setdefault(dest,[0,0])
            bucket[0] += weight
            if not (gap and i):
                bucket[1] += weight
        repeated,quiet = transitions.pop(state,(0,0))
        if not transitions:
            assert repeated==quiet==32 and y>d and all(z[0]>d for z in devices)
            right = tuple(int(held(z)==m) for t,z in devices)
            assert all(held(z)>=0 for t,z in devices)
            totals[right] += chance
            totals['empty'] += dry
            totals['empty_hit'] += dry*right[0]
            continue
        # Quiet paths cannot use a waiting transition containing a parcel
        # in the interval, even where the mechanical state stays the same.
        unit = chance/(32-repeated)
        zero = dry/(32-quiet)
        totals['days'] += 32*unit
        if not x:
            totals['T'] += 32*unit
        if not y:
            totals['U'] += 32*unit
        for z,(mult,valid) in transitions.items():
            if not x and not y and (z[0][0] or z[1][0]):
                if z[0][0]==z[1][0]:
                    code = 'together'
                elif z[0][0]:
                    code = 'other'
                else:
                    code = 'local'
                totals[code] += mult*unit
            if z not in prior:
                priority = rank(z,d,m)
                assert priority>position
                heappush(queue,(priority,z))
                prior[z] = [0,0]
            prior[z][0] += mult*unit
            prior[z][1] += valid*zero
    assert not prior
    return totals,size


def check(d,r,ks):
    answer = Counter()
    count = 0
    for m in range(2):
        mass,n = inspect(ks,m,d,r)
        answer.update(mass)
        count += n
        move.cache_clear()
        remote.cache_clear()
    assert answer['local']+answer['together']+answer['other']==1
    if len(ks)==2:
        return tuple(answer[t] for t in ((1,1),(1,0),(0,1),(0,0))),count
    dry = answer['empty']
    p = answer[1,]
    assert answer[0,]+p==1 and 2*answer['empty_hit']==dry
    values = (answer['local'],answer['together'],answer['other'],dry,answer['empty_hit'],
              p-answer['empty_hit'],p,1-dry/2,p/2,(1-p)/2,answer['T'],answer['U'],
              answer['days'])
    return values,count


def audit():
    workloads = 0
    seen = set()
    for z in read('mirror'):
        k,d,r = int(z['K']),int(z['d']),F(z['r'])
        target = tuple(map(F,list(z.values())[3:]))
        values,n = check(d,r,(k,))
        assert values==target,(k,d,r,values,target)
        workloads += n
        seen.add((k,d,r))
    assert seen=={(k,d,r) for r in (0,F(1,2),1) for d in (0,7)
                  for k in range(6,13) if r==1 or k%3==0}
    pairs = list(read('paired'))
    for z in pairs:
        values,n = check(int(z['d']),F(1),(6,9))
        assert values==tuple(map(F,list(z.values())[1:]))
        workloads += n
    clear()
    return len(seen),len(pairs),workloads


if __name__=='__main__':
    print(audit())
