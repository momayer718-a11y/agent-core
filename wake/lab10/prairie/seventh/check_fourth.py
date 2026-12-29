"""Independent checks of the proposed family and of the fixed-position census."""
from collections import Counter
from fractions import Fraction
from itertools import combinations

from check_first import ab, cells, mask, records, rollers
from check_third import release

FEET = (2,8,16)


def bottleneck(m,k):
    """Enumerate all simple cycles of the five-residue departure graph."""
    def walk(root,r,path,index,time):
        for step,length in ((1,2),(k,m)):
            wait = int((r+length)%6 == 0)
            nxt = (r+length+wait)%6
            if nxt == root:
                yield Fraction(index+step,time+length+wait)
            elif nxt not in path:
                yield from walk(root,nxt,path | {nxt},index+step,time+length+wait)
    return min(v for r in range(1,6) for v in walk(r,r,{r},0,0))


def physical_rate(m, initial, mode):
    # Explicit sets of bead positions, no word rotations or precomputed sweeps.
    a,b,c = tuple(range(0,14,2)),0,set(initial)
    stats = [0]*5
    seen = {}
    drop = -1
    for t in range(100_001):
        if t >= 7:
            if drop == -1 and c.isdisjoint(FEET):
                drop = t
            key = a,b,bytes(int(j in c) for j in range(m)),drop < 0
            if key in seen:
                start, previous = seen[key]
                return (drop,start,t-start,*(x-y for x,y in zip(stats,previous)))
            seen[key] = t,stats.copy()
        enabled = drop < 0 and mode != 'off' and not (t==6 and mode=='S')
        na,nb,act,da,db = ab(a,b,enabled)
        ask = 0 in c and 1 not in c
        dc = int(ask and b!=3)
        wait = int(ask and b==3)
        c = {(j+1)%m if (j+1)%m not in c and (j!=0 or b!=3) else j for j in c}
        a,b = na,nb
        stats = [v+d for v,d in zip(stats,(act,da,db,dc,wait))]
    raise AssertionError(('unclosed',m,mode))


def stationary(m, t):
    last = {0,2,4,6,8,11}
    positions = {j for j in range(1,m) if (t-j)%13 in last}
    if t%13 in last or t%13 == 10:
        positions.add(0)
    return positions


def audit_family():
    mounts = iter(records('mounts.csv'))
    actual_flows = iter(records('flows.csv'))
    trials = iter(records('family_cuts.csv'))
    rings = list(records('rings.csv'))
    assert len(rings)==63
    for q,r in enumerate(rings,2):
        m,k = 13*q+2,6*q+1
        initial = stationary(m,0)
        assert len(initial)==k and (int(r['q']),int(r['m']),int(r['k']),int(r['mask'])) == (q,m,k,mask(initial))
        assert r['covers']==r['after_delete']=='0'
        # The first seven alternate beads in the lifted word force a hole.
        assert any(all((i+2*j)%m in initial for j in range(7)) for i in initial)
        if q >= 4:
            other = set(cells(int(r['thinner']),m))
            assert len(other)==k-1 and r['thin_covers']=='1'
            assert all((i+1)%m not in other for i in other)
            assert all(any((j-t)%m in other for j in FEET) for t in range(m))
        wheel = [stationary(m,t) for t in range(13)]
        for t,c in enumerate(wheel):
            assert len(c)==k and all((i+1)%m not in c for i in c)
            assert {i if not i and t in (3,10) else (i+1)%m for i in c} == wheel[(t+1)%13]
        predictions = {name:physical_rate(m,initial,name) for name in ('U','S','off')}
        rate = bottleneck(m,k)
        a = (5-m%6)//2
        assert rate == (Fraction(k,m) if m%2==0 else Fraction(k+a,m+2*a+1))
        for positions in combinations(range(2,17,2),3):
            p = set(positions)
            mt = next(mounts)
            assert [int(mt[f]) for f in ('q','left','middle','right','pads')] == [q,*positions,mask(p)]
            good = 2 in p and 16 in p
            du = next((t for t in range(7,20) if wheel[t%13].isdisjoint(p)),-1)
            ds = next(t for t in range(7,16) if all((j-t)%m not in initial for j in p))
            assert (du==-1) == good
            assert (du,ds) == (int(mt['dU']),int(mt['dS']))
            assert (int(mt['usesU']),int(mt['usesS'])) == (1+int(good),int(ds>12))
            assert mt['stalled']==mt['queued']=='0'
            if not good:
                continue
            assert ds==13 and mt['three']==mt['zero']=='1'
            assert {j for j in p if any((p & s)=={j} for s in wheel)} == p
            row = next(trials)
            assert (int(row['q']),int(row['middle']),int(row['seed']))==(q,positions[1],mask(wheel[6]))
            assert (row['zeroU'],row['zeroS'],row['free'],row['once'])==('-1','13','13','26')
            assert row['use']=='0' and row['skip']==row['ban']=='7'
            times = [next(t for t in range(m) if all((j-t)%m not in wheel[(6+i)%13] for j in p))
                     for i in range(13)]
            assert times==list(map(int,row['cut'].split()))
            for name in ('U','S','off'):
                f = next(actual_flows)
                assert (int(f['q']),int(f['middle']),f['mode'])==(q,positions[1],name)
                assert tuple(int(f[h]) for h in 'drop pre period uses a b c waits'.split())==predictions[name]
                loop = int(f['period'])
                ra,rb,rc = (Fraction(int(f[h]),loop) for h in 'abc')
                if name=='U':
                    assert (ra,rb,rc)==(Fraction(5,13),Fraction(2,13),Fraction(6,13))
                else:
                    assert (ra,rb,rc)==(Fraction(1,3),Fraction(1,6),rate)
    assert all(next(it,None) is None for it in (mounts,actual_flows,trials))
    print('family OK, 63 rings x 56 placements, exact rates from residues and cells')


def legal(m):
    """Choose sorted bead positions without enumerating all bit patterns."""
    def extend(prefix,lo,hi):
        for i in range(lo,hi):
            new = prefix+(i,)
            yield new
            yield from extend(new,i+2,hi)
    for i in range(m):
        yield (i,)
        yield from extend((i,),i+2,m-int(i==0))


def from_eleven(m, initial):
    # C had a single stop at 10. Directly reconstruct its position at 11.
    c = tuple(sorted(0 if j == m-10 else (j+11)%m for j in initial))
    seen = {}
    path = []
    for t in range(11,100_011):
        if all(i not in c for i in FEET):
            return t, None
        key = t%13,c
        if key in seen:
            return -1, (path,seen[key])
        seen[key] = len(path)
        path.append(c)
        c,_,_ = rollers(c,m,t%13 in (3,10))
    raise AssertionError('unclosed after first crossing')


def audit_fixed():
    free, all_free, hist = Counter(),Counter(),Counter()
    entries, wheels = {}, {}
    for m in range(17,29):
        for init in legal(m):
            k = len(init)
            occupied = set(init)
            all_free[m,k] += 1
            # Directly seek a translate with three empty supports.
            if all(any((j-t)%m in occupied for j in FEET) for t in range(m)):
                free[m,k] += 1
            if m-3 in occupied or m-10 not in occupied:
                continue
            ds = next((t for t in range(7,16) if all((j-t)%m not in occupied for j in FEET)),-1)
            if 7 <= ds <= 10:
                du, result = ds, None
            else:
                du, result = from_eleven(m,init)
            hist[m,k,du,ds] += 1
            if du != -1 or ds < 11:
                continue
            path, pre = result
            seed,index = min((mask(path[i]),i) for i in range(pre,len(path)) if (i+11)%13==6)
            wheel = path[index:]+path[pre:index]
            assert wheels.setdefault((m,seed),wheel)==wheel
            prior = [tuple((j+t)%m for j in init) for t in range(11)]
            zero = all(set(FEET).intersection(v) for v in prior[:7])
            queue = any((j+1)%m in v for v in path for j in v)
            stall = any((j+1)%m in v for v in path for j in FEET if j in v)
            three = all(any(set(FEET).intersection(v)=={j} for v in prior[7:]+path) for j in FEET)
            entries[m,mask(init)] = k,seed,ds,int(zero),int(queue),int(stall),int(three)
        rollers.cache_clear()
    for r in records('fixed.csv'):
        key = int(r['m']),int(r['k'])
        assert all_free[key]==int(r['free_n']) and free[key]==int(r['free_live'])
    assert hist == {(int(r['m']),int(r['k']),int(r['dU']),int(r['dS_to15'])):int(r['count'])
                    for r in records('fixed_loss.csv')}
    assert sum(hist.values())==371384 and len(entries)==24
    mutual = {}
    for r in records('fixed_cuts.csv'):
        m,seed = int(r['m']),int(r['seed'])
        wheel = wheels.pop((m,seed))
        a,b = cells(5909,14),0
        assert len(wheel)==13 and mask(wheel[0])==seed
        cuts = []
        for i,c in enumerate(wheel):
            assert rollers(c,m,b==3)[0]==wheel[(i+1)%13]
            cuts.append(release(m,a,b,c,FEET,'cut'))
            if i==0:
                for action in ('ban','skip'):
                    assert release(m,a,b,c,FEET,action)==int(r[action])
            a,b = ab(a,b,True)[:2]
        assert cuts==list(map(int,r['cut'].split()))
        mutual[m,seed] = -1 not in cuts and int(r['ban'])>=0
    assert not wheels
    strong = []
    for r in records('fixed_entry.csv'):
        m,x = int(r['m']),int(r['mask'])
        k,seed,ds,zero,q,stalled,three = entries.pop((m,x))
        assert tuple(int(r[f]) for f in 'k seed dS zero queued stalled three'.split()) == (k,seed,ds,zero,q,stalled,three)
        ok = mutual[m,seed] and not free[m,k] and not stalled and three
        assert int(ok)==int(r['strong'])
        if ok:
            strong.append((m,x,q))
    assert not entries and len(strong)==16 and min(strong)==(19,174757,1)
    assert [v for v in strong if not v[2]]==[(28,89434789,0)]
    rollers.cache_clear()
    print('fixed-position census OK',sum(hist.values()),len(strong))


if __name__ == '__main__':
    audit_family()
    audit_fixed()
