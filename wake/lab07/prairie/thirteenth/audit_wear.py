"""Five, verified one seat at a time. Reflection also reverses the load shift."""
from collections import Counter
from audit import O, A, Wheel, kind, ending, rows, parts, full, same, relatives

CODE='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_~'
PHASE='ABCDEFGHIJKLMNOP'
NIL=(0,)*8


def take(h,e,L):
    return ''.join(x if d<L else '.' for x,d in zip(h,e))


def warm(q,x,e,L,k=0):
    pins=take(x,e,L)
    out=q.next(pins)
    delta=[]
    for i,d in enumerate(e):
        if pins[i]=='.':
            delta.append(max(d-1,0))
        else:
            j=(i-k)%8
            delta.append(d+1+int(out[j]!=x[j]))
    return out,tuple(delta)


def name(goal):
    return PHASE[int(goal[0])+8*(kind(goal)=='T')]


def verdict(tail,L):
    plates=[h for h,e in tail]
    plate=plates[0]
    if len(set(plates))==1 and kind(plate) in ('S','T'):
        z=[{j for j,d in enumerate(e) if d<L} for h,e in tail]
        if all(s.isdisjoint(z[i-1]) for i,s in enumerate(z)):
            return name(plate)
    result=ending(plates)
    return {'S':'+','T':'-'}.get(result,result)


class Suffix:
    def __init__(self,q,L):
        self.q=q
        self.L=L
        self.done={}

    def get(self,x,e):
        # The initial fresh state cannot recur. A nonempty transfer increases
        # some load. An entirely empty transfer cannot yield the full start.
        if len(self.done)>155000:
            self.done.clear()
        trace=[]
        v=(x,e)
        while v not in self.done and v not in trace:
            trace.append(v)
            v=warm(self.q,*v,self.L)
            assert len(trace)<4096
        if v in self.done:
            label,d,p=self.done[v]
        else:
            index=trace.index(v)
            circuit=trace[index:]
            trace=trace[:index]
            p=len(circuit)
            d=0
            label=verdict(circuit,self.L)
            for y in circuit:
                self.done[y]=label,d,p
        for y in reversed(trace):
            d+=1
            self.done[y]=label,d,p
        return label,d+1,p


def orbit_representatives(source):
    # Every circular placement was already normalized by its start angle.
    # Solve each reflected family once. Carry phase and shift back explicitly.
    visited=set()
    groups=[]
    for h in source:
        if h in visited:
            continue
        related={}
        for t in A:
            for left in [1,-1]:
                for angle in [1,-1]:
                    offset=(-angle*int(h[t]))%8
                    lift=(t,left,angle,offset)
                    s=''.join(O[(angle*int(h[(t+left*i)%8])+offset)%8] for i in A)
                    if s in source:
                        related.setdefault(s,lift)
        assert h in related and not (visited & related.keys())
        groups.append((h,related))
        visited.update(related)
    assert visited==set(source)
    return groups


def lifted(tag,lift):
    t,left,angle,offset=lift
    if tag in PHASE:
        sign=1 if PHASE.index(tag)<8 else -1
        phase=(angle*(PHASE.index(tag)+t*sign)+offset)%8
        return PHASE[phase+8*(sign*angle*left<0)]
    if tag in '+-' and left!=angle:
        return '-' if tag=='+' else '+'
    return tag


def trace(q,h,L,k=0):
    u=(h,NIL)
    seen=[]
    while u not in seen:
        assert len(seen)<4096
        seen.append(u)
        u=warm(q,*u,L,k if len(seen)==1 else 0)
    return seen,seen.index(u)


def inspect_success(record,q,origin):
    h=record['h']
    g,L,k=(int(record[a]) for a in ('g','L','shift'))
    path,t=trace(q,h,L,k)
    period=len(path)-t
    a=path[-1][0]
    assert period==2 and kind(a) in ('S','T')
    assert path[t][0]==a and all(y in (L-1,L) for x,e in path[t:] for y in e)
    positions=[''.join(str(i) for i,x in enumerate(take(board,e,L)) if x!='.') for board,e in path]
    support=positions[t:]
    assert sorted(support)==['0246','1357']
    overlap=sum(not set(s).isdisjoint(z) for s,z in zip(positions[:t],positions[1:t+1]))
    assert overlap>0
    ready=any(a[j::2]==h[j::2] for j in (0,1))
    hidden=any(all((int(h[(i+2)%8])-int(h[i]))%8==gap for i in range(j,8,2))
               for j in (0,1) for gap in (2,6))
    old=origin['endings'][g-1]
    assert old==kind(a) and a[0]==origin['phase'][g-1]
    sets=[{a[int(i)] for i in s} for s in support]
    fresh=sets[0].isdisjoint(sets[1])
    complete=','.join(''.join(map(str,e)) for y,e in path[t:])
    full(record,g,L,k,h,old,a,t,period,int(ready),int(hidden),overlap,int(fresh),','.join(support),complete)
    return name(a)


def relative(first,x):
    # Additional wear is either zero or one at each of eight stations.
    # Compare directly, including the central motion in the first press.
    return tuple(int(a!=b) for a,b in zip(first,x))


def labels(s):
    if s not in PHASE:
        return s
    return 'ST'[PHASE.index(s)//8]


def check_wear(laws,source):
    summary={(int(r['g']),int(r['L']),int(r['shift'])):r for r in rows('wear')}
    pairwise={(int(r['L']),int(r['shift'])):r for r in rows('offset')}
    arrive={}
    reset={}
    for r in parts('arrivals'):
        a=(int(r['g']),int(r['L']),int(r['shift']),r['h'])
        assert a not in arrive
        arrive[a]=r
    same_start=set()
    totals=Counter()
    for r in rows('reset'):
        g,L=int(r['g']),int(r['L'])
        target=r['target']
        step=Wheel(laws[g])
        states,t=trace(step,target,L)
        assert states[-1]==('.'*8,NIL) and t==len(states)-1==int(r['blankFrom'])==2*L
        reset[g,L,target]=True
    usedresets=set()
    representatives=orbit_representatives(source)
    assert len(arrive)==280
    for g in (5,6,7):
        q=Wheel(laws[g])
        base={r['h']:tuple(r.values())[1:] for r in rows('wear'+str(g))}
        assert base.keys()==source.keys() and all(len(v)==6 for v in base.values())
        for L in range(1,7):
            controls={}
            if g==7:
                controls={r['h']:tuple(r.values())[1:] for r in rows('move'+str(L))}
                assert controls.keys()==source.keys()
            solver=Suffix(q,L)
            shifts=range(8 if controls else 1)
            counts=[Counter() for k in shifts]
            pairs=[Counter() for k in shifts]
            for h,lifts in representatives:
                y,e=warm(q,h,NIL,L)
                computed=[solver.get(y,e[-k:]+e[:-k]) for k in shifts]
                for seed,lift in lifts.items():
                    stored=(base[seed][L-1],)+controls.get(seed,())
                    assert len(stored)==len(shifts)
                    first=stored[0][0]
                    slip=relative(seed,q.next(seed))
                    for k,word in enumerate(stored):
                        tag,t,p=computed[(lift[1]*k)%8]
                        ans=lifted(tag,lift)
                        assert word==ans+CODE[t]+CODE[p],(seed,g,L,k,word,ans,t,p)
                        c=counts[k]
                        c[labels(ans)]+=1
                        c['last']=max(c['last'],t)
                        c['period']=max(c['period'],p)
                        totals['all']+=1
                        if ans in PHASE:
                            r=arrive.pop((g,L,k,seed))
                            usedresets.add((g,L,r['target']))
                            assert inspect_success(r,q,source[seed])==ans
                            if not k:
                                totals['main']+=1
                                totals['ready']+=int(r['anyReady'])
                                same_start.add(seed)
                        if not k:
                            continue
                        dif=slip!=slip[-k:]+slip[:-k]
                        ca=pairs[k]
                        outcome=int(first in PHASE)*2+int(ans in PHASE)
                        ca['changed']+=dif
                        ca[outcome]+=1
                        if dif:
                            ca[10+outcome]+=1
                        if outcome==3:
                            ca['flip']+=labels(first)!=labels(ans)
                            ca['phase']+=labels(first)==labels(ans) and first!=ans
            for k,c in enumerate(counts):
                full(summary.pop((g,L,k)),g,L,k,c['last'],c['period'],*(c[w] for w in 'ST+-zxo?'))
                if k:
                    a=pairs[k]
                    full(pairwise.pop((L,k)),L,k,a['changed'],0,*(a[m] for m in (3,2,1,0,13,12,11,10)),
                         a['flip'],a['phase'])
            if g==7:
                print('All offsets verified at limit',L,flush=True)
        if g!=7:
            print('Seat histories verified under law',g,flush=True)
    assert not (summary or pairwise or arrive) and usedresets==set(reset)
    assert totals=={'all':2991120,'main':88,'ready':36}
    assert len(same_start)==16 and len({min(relatives(h)) for h in same_start})==4
    print('All 2,991,120 wear histories and all 280 successes verified.',flush=True)
