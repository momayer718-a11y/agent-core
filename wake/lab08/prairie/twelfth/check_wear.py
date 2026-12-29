"""Backwards absorption of three separately simulated pairs of rods."""
from collections import Counter
from functools import cache
from fractions import Fraction as F
from separate import BASE,advance,held,number,pulse,read,clear,cells,stringify

ROOT = ((BASE,BASE,BASE),-1,())


def position(z,m):
    return int(held(z)==m) if held(z)>=0 else -1


def next_day(old,j,k,d,m):
    devices,left,first = old
    phase = 1 if left==-1 else -1
    wheel = -1 if left==0 else 1
    arrivals = pulse(j,m,wheel)
    updated = [advance(dev,phase,arrivals,3,k,rule) for rule,dev in enumerate(devices)]
    after,service = zip(*updated)
    assert all(x[3]==after[0][3] for x in after)
    for i in range(2):
        assert after[1][i][2]==after[2][i][2]
        if after[1][i][2]!=devices[1][i][2]:
            assert all(f!=i+1 for f in service)
    if not first and arrivals!=pulse(j,m,1):
        first = tuple(item for a,f in updated for item in (int(f==m+1),position(a,m)))
    if left<0:
        future = d if after[0][3]==k else -1
    else:
        future = max(left-1,0)
    return (after,future,first),service


def pay(g,m):
    result = []
    for u in g[1:]:
        for i,h in ((u,g[0]),(g[0],u)):
            result.extend((int(i==1+m and i!=h),int(i==2-m and i!=h)))
    return result


def stats(index):
    *_,missed,old,_,_,p,f,n = index
    lost = not missed
    wrong = int(old==0)
    return (p,f,n,int(p<f),int(p>f),int(f>p+n),int(p+n==2 and not f),p*n,
            int(lost and wrong),wrong*f,int(lost and wrong and f and not p+n),
            int(old==1 and p*n and not f),int(old==1 and p*n and not f and lost),F(1,2))


def solve(k,d,m):
    @cache
    def tail(z):
        outcomes = [next_day(z,j,k,d,m) for j in range(4)]
        exit_count = sum(state!=z for state,g in outcomes)
        if not exit_count:
            a,remaining,t = z
            assert remaining==0 and t
            scars = a[1][0][2],a[1][1][2]
            index = (m,*scars,*t,*(position(q,m) for q in a))
            assert min(index[-3:])>=0
            for i in range(3):
                assert sum(g[i]!=0 for state,g in outcomes)==2
            return (0,)*9,{index:F(1)},{index:0}
        ledger = [4]+[0]*8
        dist = Counter()
        depth = {}
        for target,hit in outcomes:
            for j,x in enumerate(pay(hit,m),1):
                ledger[j] += x
            if target==z:
                continue
            steps,mass,least = tail(target)
            for i,t in enumerate(steps):
                ledger[i] += t
            for key,v in mass.items():
                dist[key] += v
                depth[key] = min(depth.get(key,100000),1+least[key])
        return (tuple(F(q,exit_count) for q in ledger),
                {idx:p/exit_count for idx,p in dist.items()},depth)
    answer = tail(ROOT)
    tail.cache_clear()
    return answer


def audit():
    data = cells('wear',2)
    joint = cells('wear_joint',14)
    examples = {(int(z['K']),int(z['d']),z['kind']):z for z in read('wear_examples')}
    orders = []
    kinds = {'strict':10,'reverse':11,'harm':4,'only_far_wrong':6}
    covered = entries = 0
    for k,d in data:
        ledger = [0]*9
        summary = [0]*14
        counts = {}
        shortest = {}
        for m in range(2):
            days,mass,length = solve(k,d,m)
            assert sum(mass.values())==1
            for i,v in enumerate(days):
                ledger[i] += v/2
            for index,v in mass.items():
                counts[index] = v/2
                fields = stats(index)
                for j,x in enumerate(fields):
                    summary[j] += x*v/2
                for kind,j in kinds.items():
                    if fields[j]:
                        shortest[kind] = min(shortest.get(kind,100000),length[index])
        target = {key[2:]:val[0] for key,val in joint.items() if key[:2]==(k,d)}
        assert counts==target
        entries += len(counts)
        assert (ledger[0],*summary,*ledger[1:])==data[k,d],(k,d)
        for kind,n in sorted(shortest.items()):
            rec = examples[k,d,kind]
            w = rec['orders'].replace(' ','')
            m = int(rec['drive'])
            assert len(w)==int(rec['days'])==n
            z = ROOT
            for t,j in enumerate(map(int,w),1):
                old = z
                z,catches = next_day(z,j,k,d,m)
                for i,name in enumerate(('plain','far','near')):
                    q = z[0][i]
                    day = (k,d,kind,m,t,j,1 if old[1]<0 else -1,-1 if old[1]==0 else 1,
                           int(bool(z[2]) and not old[2]),name,number(q[0]),number(q[1]),
                           q[2],held(q),q[3],stringify([z[0][1][j][2] for j in range(2)]),
                           catches[i])
                    orders.append(tuple(map(str,day)))
            final = (m,0,0,*z[2],*(position(q,m) for q in z[0]))
            assert stats(final)[kinds[kind]]
            covered += 1
    assert len(examples)==covered and entries==len(joint)
    assert orders==[tuple(z.values()) for z in read('wear_diary')]
    clear()
    return len(data),len(joint),covered,len(orders)


if __name__=='__main__':
    print(audit())
