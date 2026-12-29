"""A separate implementation. No imports from the generators."""
from collections import Counter, defaultdict
from itertools import combinations, permutations, product
from pathlib import Path
from functools import cache

ROOT=Path(__file__).resolve().parent
O='01234567'
P=O+'.'
A=range(8)
TRIOS=tuple(map(''.join,product(P,repeat=3)))
RANGES={k:list(combinations(A,k)) for k in range(3,8)}


def rows(name):
    with (ROOT/(name+'.tsv')).open() as f:
        cols=f.readline().strip().split('\t')
        assert len(cols)==len(set(cols))
        for line in f:
            yield dict(zip(cols,line.rstrip('\n').split('\t'),strict=True))


def parts(stem):
    paths=sorted(ROOT.glob(stem+'[0-9]*.tsv'),key=lambda y:int(y.stem[len(stem):]))
    for i,f in enumerate(paths,1):
        assert f.stem==stem+str(i)
        yield from rows(f.stem)


def same(r,fields,*values):
    for k,w in zip(fields.split(),values,strict=True):
        assert r[k]==str(w),(k,w,r)


def full(r,*values):
    assert tuple(r.values())==tuple(map(str,values)),(r,values)


def algebra():
    # Bound sqrt(2) above and below. A linear score maximized by exactly
    # the same indices at both endpoints has that answer throughout.
    lo,hi=1414213,1414214
    assert lo*lo<2*10**12<hi*hi
    def scores(t):
        half=(2000000,t,0,-t,-2000000,-t,0,t)
        return [[half[(v-w)%8] if v!=8 else 0 for w in A] for v in range(9)]
    endpoints=(scores(lo),scores(hi))
    indices={r['code']:int(r['g']) for r in rows('laws')}
    out={g:dict(zip(TRIOS,k,strict=True)) for k,g in indices.items()}
    declared={(int(r['a']),int(r['b'])):int(r['g']) for r in rows('weights')}
    expect={(a,b) for a,b in product(range(9),repeat=2) if a+b and
            not any(a%n==b%n==0 for n in range(2,9))}
    assert set(declared)==expect and len(declared)==45
    assert sorted(out)==list(range(1,15))
    for item in rows('laws'):
        assert list(declared.values()).count(int(item['g']))==int(item['n'])
    for (a,b),g in declared.items():
        for u in TRIOS:
            x,y,z=map(P.index,u)
            high=[]
            for d in endpoints:
                v=[a*d[y][j]+b*(d[x][j]+d[z][j]) for j in A]
                m=max(v)
                high.append([k for k in A if v[k]==m])
            assert high[0]==high[1]
            q=O[high[0][0]] if len(high[0])==1 else '.'
            assert q==out[g][u],(a,b,u)
    return out


def direction(a,b):
    x=int(b)-int(a)
    if abs(x)==4:
        return None
    return x+8 if x < -4 else (x-8 if x>4 else x)


def segments(h):
    return tuple(direction(v,h[(i+1)%len(h)]) for i,v in enumerate(h))


@cache
def kind(h):
    if '.' in h:
        return 'B'
    arc=segments(h)
    if None in arc:
        return 'X'
    if min(arc)==max(arc) and arc[0] in (-1,1):
        return 'S' if arc[0]==1 else 'T'
    return str(sum(arc)//8)


def ending(circuit):
    kinds={kind(k) for k in circuit}
    if len(circuit)==1 and kinds<={'S','T'}:
        return kind(circuit[0])
    if kinds<={'S','1'}: return '+'
    if kinds<={'T','-1'}: return '-'
    if kinds=={'0'}: return 'z'
    if kinds<={'X','B'}: return 'x'
    return 'o'


class Wheel:
    def __init__(self,lookup):
        self.rule=lookup
        self.step_cache={}

    def next(self,h):
        if h not in self.step_cache:
            a=zip(h[-1:]+h[:-1],h,h[1:]+h[:1])
            self.step_cache[h]=''.join(self.rule[x+y+z] for x,y,z in a)
        return self.step_cache[h]

    def run(self,h):
        # Histories here are short enough to search the list directly.
        trail=[]
        while h not in trail:
            assert len(trail)<4096
            trail.append(h)
            h=self.next(h)
        split=trail.index(h)
        return trail[:split],trail[split:]


def relatives(h):
    t=tuple(map(int,h))
    for i,s,z in product(A,(1,-1),(1,-1)):
        yield ''.join(O[(z*(t[(i+s*j)%8]-t[i]))%8] for j in A)


def origin(laws):
    origins={r['start']:r for r in rows('shapes')}
    assert set(origins)=={'0'+''.join(y) for y in permutations('1234567')}
    audited=set()
    for h,r in origins.items():
        if h!=r['representative']:
            continue
        family=set(relatives(h))
        assert min(family)==h
        for x in family:
            audited.add(x)
            full(origins[x],x,kind(x),h,len(family))
    assert audited==set(origins)
    assert all(r['representative'] in origins and
               origins[r['representative']]['representative']==r['representative'] for r in origins.values())
    checks={(int(r['g']),r['kind']):r for r in rows('starts')}
    seen=set()
    classes=Counter()
    summary=Counter()
    losses=Counter()
    positive=set()
    for r in parts('traces'):
        g,h=int(r['g']),r['start']
        if not seen or current!=g:
            current=g
            plate=Wheel(laws[g])
        assert (g,h) not in seen and h in origins
        seen.add((g,h))
        t,y=plate.run(h)
        k=kind(h)
        tail=ending(y)
        tag={'z':'zero','o':'other','x':'stop'}.get(tail,tail)
        cnt=Counter(map(kind,t+y))
        full(r,g,h,k,len(t),len(y),','.join(y),tag,cnt['X']+cnt['B'],cnt['B'],cnt['X'])
        summary[g,k,tail]+=1
        classes[len(y)]+=1
        if k=='0':
            if tag in ('S','T'): positive.add(h)
            losses[tag]+=1
    assert len(seen)==70560 and classes=={1:58174,2:11106,4:1280}
    for (g,k),r in checks.items():
        counts=[summary[g,k,u] for u in 'ST+-zxo?']
        full(r,g,k,sum(counts),*counts)
    assert sum(int(r['count']) for r in checks.values())==70560
    assert len(positive)==176 and len({origins[h]['representative'] for h in positive})==7
    assert losses==dict(S=368,T=368,**{'+':600,'-':600,'zero':5168,'stop':912,'other':272})
    print('All 45 ratios and 70,560 normalized first histories passed.',flush=True)
    return positive


def thin(h):
    # Count crossings of the angular cut. Any half turn invalidates this path.
    angles=tuple(map(int,h))
    edges={}
    for i,j in product(A,repeat=2):
        step=angles[j]-angles[i]
        edges[i,j]=50 if abs(step)==4 else (step < -4)-(step>4)
    ans=[]
    for k,paths in RANGES.items():
        pos=neg=False
        for path in paths:
            w=sum(edges[path[j-1],v] for j,v in enumerate(path))
            pos|=w==1
            neg|=w==-1
            if pos and neg:
                break
        ans.append('0pnb'[int(pos)+2*int(neg)])
    return ''.join(ans)


def validate_scope():
    initial={}
    weight=0
    summaries=Counter()
    for r in rows('rings2'):
        h=r['h']
        assert h[0]=='0' and len(h)==8 and kind(h)=='0'
        diffs=segments(h)
        variants={diffs[i:]+diffs[:i] for i in A}
        assert diffs==min(variants) and h not in initial and len(variants)==int(r['copies'])
        assert r['part']==thin(h)
        m=len(variants)
        weight+=m
        initial[h]=r
        for j,c in enumerate(r['endings'],1):
            if c not in 'ST': continue
            hasP=any(x in 'pb' for x in r['part'])
            hasN=any(x in 'nb' for x in r['part'])
            answers=['0pnb'[hasP+2*hasN]]+list(r['part'])
            for k,x in zip((0,3,4,5,6,7),answers):
                if c=='T':
                    x={'p':'n','n':'p'}.get(x,x)
                cat='unique' if len(set(h))==8 else 'repeat'
                summaries[cat,j,k,x,False]+=1
                summaries[cat,j,k,x,True]+=m
    dp={0:1}
    for _ in A:
        dp={i:sum(dp.get(i-k,0) for k in range(-3,4)) for i in range(-24,25)}
    assert weight==dp[0]==398567 and len(initial)==49852
    remaining={(u,g,d) for u,g,d in product(('unique','repeat'),range(1,15),(0,3,4,5,6,7))}
    for r in rows('thin'):
        u,g,k=r['type'],int(r['g']),int(r['size'])
        remaining.remove((u,g,k))
        full(r,u,g,k,*(summaries[u,g,k,x,seq] for seq in (False,True) for x in '0pnb'))
    assert not remaining
    return initial


def initial_data(laws,source):
    stats={int(r['g']):r for r in rows('stats2')}
    wins=set()
    for g in range(1,15):
        roller=Wheel(laws[g])
        c=Counter()
        tmax=pmax=0
        for h,r in source.items():
            trail,tail=roller.run(h)
            status=ending(tail)
            assert r['endings'][g-1]==status
            a=tail[0][0] if status in 'ST' else '.'
            assert r['phase'][g-1]==a
            if status in 'ST':
                wins.add(h)
                assert r['part'][1]=='b'
            tmax=max(len(trail),tmax)
            pmax=max(len(tail),pmax)
            c[status]+=1
        full(stats[g],g,tmax,pmax,*(c[v] for v in 'ST+-zxo?'))
    assert len(wins)==1166 and len({min(relatives(h)) for h in wins})==304
    print('Every zero-turn orbit, all typed subsequences and 697,928 histories passed.',flush=True)


def summaries(h):
    # Use counts at each absolute angle, then an integer packing that
    # preserves the full multiset of ordered pieces for each window length.
    colors=tuple(map(int,h))
    histograms=[]
    for q in A:
        x=tuple((v+q)%8 for v in colors)
        histograms.append((bytes(x.count(i) for i in A),x))
    key=max(t[0] for t in histograms)
    yield key
    rel=bytes(x+3 for x in segments(h))
    def windows(word,n):
        series=word*2
        return b''.join(sorted(series[i:i+n] for i in A))
    for k in range(1,8):
        yield key+windows(rel,k)
    choices=[bytes(a) for b,a in histograms if b==key]
    for k in range(2,9):
        yield max(windows(q,k) for q in choices)


def statistics(ids,terminal):
    # Count ordered choices incrementally against only the earlier rings.
    by=[Counter() for _ in range(14)]
    tally=[[0]*5 for _ in range(14)]
    for j,num in enumerate(ids):
        for a,s,c in zip(tally,terminal[num],by):
            a[0]+=j
            if s in 'ST':
                a[2]+=c['T' if s=='S' else 'S']
                a[4]+=c['other']
            if s in 'S+':
                a[3]+=c['-']+c['T']
            elif s in 'T-':
                a[3]+=c['+']+c['S']
            else:
                assert s in 'zox'
                a[4]+=c['S']+c['T']
                c['other']+=1
            c[s]+=1
    return tally


def fragments(source):
    groups=[defaultdict(list) for _ in range(15)]
    shapes=[]
    terminal=[]
    for n,(h,r) in enumerate(source.items()):
        shapes.append(min(relatives(h)))
        terminal.append(r['endings'])
        for buckets,s in zip(groups,summaries(h),strict=True):
            buckets[s].append(n)
    expected={(r['key'],int(r['g'])):r for r in rows('match')}
    names=['H']+[str(x)+str(k) for x in 'RA' for k in range(1,8)]
    for name,buckets in zip(names,groups,strict=True):
        allpairs=[[0]*5 for _ in range(14)]
        nonmirror=[[0]*5 for _ in range(14)]
        shared=0
        for indices in buckets.values():
            if len(indices)<=1:
                continue
            shared+=1
            scores=statistics(indices,terminal)
            split=defaultdict(list)
            for index in indices:
                split[shapes[index]].append(index)
            overlap=[statistics(c,terminal) for c in split.values() if len(c)>1]
            for k,r in enumerate(scores):
                for j,value in enumerate(r):
                    allpairs[k][j]+=value
                    nonmirror[k][j]+=value-sum(o[k][j] for o in overlap)
        for g in range(1,15):
            full(expected.pop((name,g)),name,g,len(buckets),shared,*allpairs[g-1],*nonmirror[g-1])
    assert not expected
    print('Absolute and relative fragment classes and all unordered pair totals passed.',flush=True)


def check_gap(q,row,h,goal):
    trail,loop=q.run(h)
    k=ending(loop)
    good=kind(goal)
    if loop==[goal]:
        score='E'
    elif k in 'ST':
        score='R' if k==good else 'V'
    elif k in '+-':
        score='w' if (k=='+')==(good=='S') else 'v'
    else:
        score=k
    counts=Counter(kind(x) for x in trail+loop)
    same(row,'firstEnd period cycle verdict blanks blocks',len(trail),len(loop),
         ','.join(loop),score,counts['B'],counts['X'])
    return score


def gaps(laws,source):
    codes=(5,6,7)
    gaps={r['input']:r for r in rows('differ')}
    for t in TRIOS:
        v=[laws[g][t] for g in codes]
        if len(set(v))!=1:
            full(gaps.pop(t),t,*v)
            assert len(set(v))==3 and t.count('.')==1
        if '.' not in t:
            assert '.' not in v
    assert not gaps
    missing=list(rows('broken'))
    assert len(missing)==4368
    for g in range(1,15):
        q=Wheel(laws[g])
        remaining={(u,'gap',0) for u in range(256)}|{(u,'mark',v) for u in A for v in range(1,8)}
        for r in missing:
            if int(r['g'])!=g:
                continue
            d=int(r['index'])
            if r['test']=='gap':
                h=''.join('.' if d&(1<<i) else k for i,k in enumerate(O))
                longest=max(i for i in range(9) if '.'*i in h+h)
                remaining.remove((d,'gap',0))
                same(r,'longest shift',longest,'-')
            else:
                a=int(r['shift'])
                remaining.remove((d,r['test'],a))
                h=O[:d]+O[(d+a)%8]+O[d+1:]
                same(r,'longest',0)
            same(r,'damaged holes',h,h.count('.'))
            score=check_gap(q,r,h,O)
            if r['test']=='gap':
                if g==7:
                    assert (score=='E')==(longest<3)
                if longest>=3:
                    assert score!='E'
        assert not remaining
    summary={(r['h'],int(r['g'])):r for r in rows('families')}
    for g in codes:
        q=Wheel(laws[g])
        details={(r['h'],int(r['age']),int(r['site'])):r for r in rows('age'+str(g))}
        after={}
        assert len(details)==17088
        for h,r in source.items():
            if r['endings'][g-1] not in 'ST':
                continue
            prefix,loop=q.run(h)
            assert len(loop)==1 and kind(loop[0]) in 'ST'
            final=loop[0]
            amounts=Counter()
            for t,x in enumerate(prefix+loop):
                for j in A:
                    a=details.pop((h,t,j))
                    same(a,'last current goal',len(prefix),x,final)
                    y=x[:j]+'.'+x[j+1:]
                    assert after.setdefault(y,final)==final
                    amounts[check_gap(q,a,y,final)]+=1
            full(summary.pop((h,g)),h,g,final,len(prefix),8*(len(prefix)+1),
                 *(amounts[k] for k in 'ERVwvzxo?'))
        assert not details and len(after)==6979
    assert not summary
    print('All 4,368 stable disruptions and 51,264 interventions during development passed.',flush=True)


def first_three():
    data=algebra()
    old=origin(data)
    initial=validate_scope()
    initial_data(data,initial)
    assert sum(int(r['copies']) for h,r in initial.items() if len(set(h))==8 and
               set(r['endings']) & {'S','T'})==len(old)
    fragments(initial)
    gaps(data,initial)
    return data,initial
