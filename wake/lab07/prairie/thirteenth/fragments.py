"""Second experiment. Match fragments without testing every pair separately."""
from collections import Counter, defaultdict
from itertools import combinations, product
from rings import (D, Press, group_list, readout, roll, turns, family, table,
                   read, transform, endtype, norm)

SYMBOLS={'S':'S','T':'T','+':'+','-':'-','zero':'z','stop':'x','other':'o','cut':'?'}
KEYS=['H']+[v+str(k) for v in ('R','A') for k in range(1,8)]
PARTS={k:list(combinations(range(8),k)) for k in range(3,8)}
GAPS=[[((j-i+4)%8)-4 for j in range(8)] for i in range(8)]
SHIFTS=[str.maketrans(D,roll(D,k)) for k in range(8)]


def windings():
    for first in product(range(-3,4),repeat=7):
        last=-sum(first)
        if last < first[0] or last>3 or min(first)!=first[0]:
            continue
        t=first+(last,)
        if any(roll(t,i)<t for i in range(1,8)):
            continue
        p=next(i for i in (1,2,4,8) if roll(t,i)==t)
        h='0'
        for x in first:
            h+=D[(int(h[-1])+x)%8]
        assert readout(h)=='0' and turns(h)==t
        yield h,p


def partial(h):
    values = list(map(int,h))
    d = [[GAPS[i][j] for j in values] for i in values]
    flags = []
    for index in PARTS.values():
        m=0
        for r in index:
            prev=r[-1]
            total=0
            for q in r:
                x=d[prev][q]
                if x==-4:
                    break
                total+=x
                prev=q
            else:
                if total==8:
                    m|=1
                if total==-8:
                    m|=2
            if m==3:
                break
        flags.append('0pnb'[m])
    return ''.join(flags)


def pieces(word,n):
    x=word*2
    return ''.join(sorted(x[i:i+n] for i in range(8)))


def palette(h):
    choices=defaultdict(list)
    for t in SHIFTS:
        y=h.translate(t)
        choices[''.join(sorted(y))].append(y)
    best=min(choices)
    return best,choices[best]


def memo(h):
    color,frames=palette(h)
    gaps=''.join(str(z+3) for z in turns(h))
    return color,frames,gaps


def key(info,name):
    color,frames,gaps=info
    if name=='H':
        return color
    k=int(name[1])
    if name[0]=='R':
        return color+pieces(gaps,k)
    return min(pieces(x,k+1) for x in frames)


def signatures():
    words=list(windings())
    assert Counter(p for h,p in words)=={1:1,2:3,4:56,8:49792}
    assert sum(p for h,p in words)==398567
    hlist=[h for h,p in words]
    outcomes={h:'' for h in hlist}
    phase={h:'' for h in hlist}
    log=[]
    for g,code in group_list():
        press=Press(code)
        label=Counter()
        late=largest=0
        for h in hlist:
            path,t,y=press.path(h)
            if t is None:
                result='?'
            else:
                result=SYMBOLS[endtype(path[t:])]
                late=max(late,t)
                largest=max(largest,len(path)-t)
            outcomes[h]+=result
            phase[h]+=y[0] if result in 'ST' else '.'
            label[result]+=1
        assert sum(label.values())==49852
        log.append((g,late,largest,*(label[c] for c in 'ST+-zxo?')))
    items=[(h,p,partial(h),outcomes[h],phase[h]) for h,p in words]
    return items,log


def count_pairs(indices,outcome,n):
    # [total, either unresolved, opposite regular, opposite one-turn, regular vs no one-turn]
    total=len(indices)*(len(indices)-1)//2
    rows=[]
    for g in range(n):
        a=Counter(outcome[i][g] for i in indices)
        p,m=a['S'],a['T']
        null=a['z']+a['x']+a['o']
        known=len(indices)-a['?']
        rows.append((total,total-known*(known-1)//2,p*m,(p+a['+'])*(m+a['-']),(p+m)*null))
    return rows


def accumulate(sums,rows):
    for dst,counts in zip(sums,rows):
        for i,v in enumerate(counts):
            dst[i]+=v


def matched(items):
    words=[r[0] for r in items]
    outcome=[r[3] for r in items]
    info=list(map(memo,words))
    reflection=list(map(family,words))
    n=len(outcome[0])
    records=[]
    for name in KEYS:
        bins=defaultdict(list)
        for i,item in enumerate(info):
            bins[key(item,name)].append(i)
        total=[[0]*5 for _ in range(n)]
        same=[[0]*5 for _ in range(n)]
        shared=0
        for ids in bins.values():
            if len(ids)<2:
                continue
            shared+=1
            accumulate(total,count_pairs(ids,outcome,n))
            orbit=defaultdict(list)
            for i in ids:
                orbit[reflection[i]].append(i)
            for q in orbit.values():
                if len(q)>1:
                    accumulate(same,count_pairs(q,outcome,n))
        for g,(a,b) in enumerate(zip(total,same),1):
            extra=[u-v for u,v in zip(a,b)]
            assert min(extra)>=0
            records.append((name,g,len(bins),shared,*a,*extra))
    return records


def mask(pattern):
    plus=any(c in 'pb' for c in pattern)
    minus=any(c in 'nb' for c in pattern)
    return '0pnb'[int(plus)+2*int(minus)]


def subsets(items):
    result=Counter()
    for h,p,partial_word,results,phase in items:
        cat='unique' if len(set(h))==8 else 'repeat'
        for i,r in enumerate(results,1):
            if r not in 'ST':
                continue
            for k,v in [*enumerate(partial_word,3),(0,mask(partial_word))]:
                if r=='T':
                    v='0npb'['0pnb'.index(v)]
                result[cat,i,k,v,'rings']+=1
                result[cat,i,k,v,'starts']+=p
    return [(c,g,k,*(result[c,g,k,v,unit] for unit in ('rings','starts') for v in '0pnb'))
            for c in ('unique','repeat') for g in range(1,15) for k in (0,3,4,5,6,7)]


def tables():
    items,stats=signatures()
    records=matched(items)
    return {
        'rings2.tsv':table('h copies part endings phase',items),
        'stats2.tsv':table('g latest period S T plus minus zero stop other cut',stats),
        'match.tsv':table('key g classes shared pairs cut opposite weak lost diffPairs diffCut diffOpp diffWeak diffLost',records),
        'thin.tsv':table('type g size neither same opposite both startNeither startSame startOpp startBoth',subsets(items))}
