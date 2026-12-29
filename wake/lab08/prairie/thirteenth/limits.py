"""Reachability and exact limiting proportions. No random sampling."""
from collections import Counter
from fractions import Fraction
from yard import yard, csv, show, ratio, transplant
from first import FIELDS, score

NAMES = FIELDS.split(',')+['one_exit','two_exits','four_exits','with_next','all_next']
NEXT = (1,2,3)
ORDER = ('old','other')


def canonical(p,L):
    return sum((p>>i & 1) << (2*i+1) for i in range(L))


def phase(s,L):
    return sum(((s^(s>>1))>>(2*i) & 1)<<i for i in range(L))


def span(deltas):
    paths = {0:()}
    for name,d in deltas:
        if d not in paths:
            paths.update({x^d:seq+(name,) for x,seq in paths.items()})
    return paths


def period(L):
    return 2*(1<<L.bit_length())


def closure(L,nxt,f,n):
    d = 2*L
    mask = (1<<d)-1
    T = period(L)

    def move(s,i):
        return (nxt[s>>d][i]<<d) | nxt[s&mask][i]

    def shift(s,times):
        for _ in range(times):
            s = move(s,1)
        return s

    start = (f<<d)|n
    base = start
    deltas = []
    for r in range(T):
        for i in (2,3):
            change = shift(move(base,i),T-r-1)^start
            assert phase(change>>d,L)==phase(change&mask,L)==0
            deltas.append((str(r+1)+'-'+str(i),change))
        base = move(base,1)
    assert base==start
    paths = span(deltas)
    return [((s>>d)^f,(s&mask)^n,path) for s,path in paths.items()]


def group(L):
    exits,nxt = yard(L)
    read = [row[0] for row in exits]
    T = period(L)
    size = 4**L
    frequency = Counter()
    for seed in range(size):
        s = seed
        for _ in range(T):
            s = nxt[s][1]
        assert s==seed
        p = phase(seed,L)
        frequency[p] += 1
        # Translate every intermediate lane by the path of the survey train.
        a = canonical(p,L)
        n = nxt[seed][0]
        m = nxt[a][0]
        assert read[a]==0
        assert tuple(x^read[seed] for x in exits[n])==exits[m]
    assert set(frequency.values())=={2**L} and len(frequency)==2**L

    cases = []
    detail = []
    examples = {}
    bins = {(h,c):Counter() for h in range(T) for c in ORDER}
    for p in range(2**L):
        a = canonical(p,L)
        n = nxt[a][0]
        b = read[n]
        if not b:
            continue
        f,*alt = nxt[n]
        e = read[f]
        D = f^n
        shifts = closure(L,nxt,f,n)
        K = len(shifts)
        unit = size//K
        assert K*unit==size
        cases.append((L,p,b,e,D,T,K,max(len(seq) for _,_,seq in shifts)))
        start = (f,n,*alt)
        current = shifts
        for h in range(T):
            rank = len({read[f],*(read[u] for u in alt)})
            assert rank in (1,2,4) and ((read[f] in [read[u] for u in alt])==(rank<4))
            label = {1:'one_exit',2:'two_exits',4:'four_exits'}[rank]
            delta = tuple(f^u for u in alt)
            off = tuple(read[f]^read[u] for u in alt)
            assert off[0]^off[1]==off[2]
            m = [(0,'old')]+[(j,'other') for j in NEXT if j!=b]
            outcomes = [Counter(),Counter()]
            then = []
            for u,v,path in current:
                x,y,z = (u^w for w in delta)
                assert (read[u]^read[x],read[u]^read[y],read[u]^read[z])==off
                r,w = transplant(u,v,D)
                others = read[x],read[y],read[z]
                for j,c in m:
                    count = outcomes[c=='other']
                    items = score(j,e,read[u],read[v],read[r],read[w],others)
                    count.update(['worlds',label,*(NAMES[k] for k in items)])
                    if items[-1]!=8:
                        continue
                    assert rank==4
                    keep = []
                    for i in NEXT:
                        fu,nv = nxt[u][i],nxt[v][i]
                        ru,pu = transplant(fu,nv,D)
                        later = tuple(read[nxt[q][i]] for q in (x,y,z))
                        if score(j,e,read[fu],read[nv],read[ru],read[pu],later)[-1]==8:
                            keep.append(i)
                    count['with_next'] += len(keep)
                    count['all_next'] += (len(keep)==3)
                    key = (L,h,c,len(keep))
                    if key not in examples:
                        examples[key] = (p,j,show(path) or '-',u,v,show((x,y,z)),show(keep) or '-')
                then.append((nxt[u][1],nxt[v][1],path))
            assert len(set((u,v) for u,v,_ in then))==K
            for i,c in enumerate(ORDER):
                count = outcomes[i]
                assert count['worlds']==(i+1)*K
                for name,val in count.items():
                    bins[h,c][name] += val*unit
                detail.append((L,p,h,c,rank,*[count[key] for key in NAMES[:11]+NAMES[-2:]]))
            current = then
            f,n,*alt = [nxt[s][1] for s in (f,n,*alt)]
        assert current==shifts and (f,n,*alt)==start
    groups = []
    for (h,c),counters in bins.items():
        assert counters['worlds']==len(cases)*size*(1+(c=='other'))
        groups.append((L,h,c,*(counters[k] for k in NAMES)))
    return cases,detail,groups,[(*key,*v) for key,v in sorted(examples.items())]


def averages(groups):
    for key in (3,4,5,6,'all'):
        for c in ORDER:
            mass = Counter()
            for L,h,q,*row in groups:
                if c!=q or key not in (L,'all'):
                    continue
                # Undo the common scale per phase class, restore all starts.
                for name,val in zip(NAMES,row):
                    mass[name] += Fraction(val,2**L*period(L)*(3 if name=='with_next' else 1))
            n = mass['worlds']
            yield (key,c,int(n),*[ratio(mass[name]/n) for name in NAMES[1:]])


def run():
    data = [[],[],[],[]]
    for L in (3,4,5,6):
        for dest,rows in zip(data,group(L)):
            dest.extend(rows)
    return {
        'classes.csv':csv('L,phase,b,immediate,D,T,support,blocks_bound',data[0]),
        'residues.csv':csv('L,phase,h,claim,distinct,'+FIELDS+',with_next,all_next',data[1]),
        'late.csv':csv('L,h,claim,'+','.join(NAMES),data[2]),
        'late_examples.csv':csv('L,h,claim,next_count,phase,j,blocks,F,N,alternatives,next',data[3]),
        'late_avg.csv':csv('L,claim,starts,'+','.join(NAMES[1:]),averages(data[2]))}


if __name__=='__main__':
    print(run()['late_avg.csv'])
