"""Independent orbit decomposition, first meeting recursion, and erasure proof."""
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import product,permutations
from math import lcm
from audit_idle import references,SOURCES,FORMS,numbers,table

MENU = tuple(permutations(SOURCES))
READ = (1,3,6,12)


def code(seq):
    return ''.join(str(x) for x in seq)


class Relation:
    def __init__(self,m,guide):
        self.m = m
        self.gate = guide
        self.first = {q for *_,roots in m.starts for q in roots}
        self.graph = [{} for _ in MENU]
        reached = set(self.first)
        work = list(reached)
        cache1 = {}

        def rider(u,i):
            if (u,i) not in cache1:
                exit_no = m.out[m.marks[u]][i]
                j = guide[exit_no]
                x,hit = m.routes(u)[i]
                y,wipe = m.routes(x)[j]
                cache1[u,i] = y,hit|wipe,j,m.out[m.marks[x]][j]
            return cache1[u,i]

        while work:
            u = work.pop()
            for (a,b,c),col in zip(MENU,self.graph):
                v,r,i,x = rider(u,a)
                w,s,j,y = rider(v,b)
                dest,t,k,z = rider(w,c)
                col[u] = dest,r|s|t,(i,j,k),(x,y,z)
                if dest not in reached:
                    work.append(dest)
                    reached.add(dest)
        self.moves = {u:tuple(col[u][0] for col in self.graph) for u in reached}

    def check_images(self,word,summary,board):
        assert len(self.first)==int(board['initial'])
        assert len(self.moves)==int(board['closure'])
        for i,seq in enumerate((range(6),word)):
            image = set(self.moves)
            for t,index in enumerate(seq):
                col = self.graph[index]
                image = {col[u][0] for u in image}
                if i and len(image)>1:
                    summary[t,0] += 1
                    summary[t,1] += len(image)-1
                if len(image)==1:
                    break
            if i:
                assert len(image)==int(board['left'])==1
                assert board['status']=='merged'
            else:
                assert len(image)==int(board['fixed'])

    def force(self,order,f,n):
        # Follow the live stream on a separate branch, including second trips.
        u,v = f,n
        seen = set()
        while (u,v) not in seen:
            seen.add((u,v))
            for lane in order:
                back = self.gate[self.m.out[self.m.marks[u]][lane]]
                for i in (lane,back):
                    u = self.m.routes(u)[i][0]
                    v = self.m.routes(v)[i][0]
            if u==v:
                return len(seen)
        raise AssertionError('unmerged replay')


def orbit(root,edges):
    pos = {}
    chain = []
    u = root
    while u not in pos:
        pos[u] = len(chain)
        chain.append(u)
        u = edges[u][0]
    tail = chain[pos[u]:]
    washes = 0
    for v in tail:
        washes |= edges[v][1]
    return pos[u],len(tail),tail,washes


def difference(a,b):
    return sum(x!=y for x,y in zip(a,b))


def values():
    hist = Counter()
    cuts = Counter()
    bills = Counter()
    erasure = list(table('erasure'))
    word = [MENU.index(tuple(map(int,r['order']))) for r in erasure]
    summary = Counter()
    boards = {(*numbers(r,'L g rest_phase'),r['guide']):r for r in table('boards')}
    key = lambda r: (*numbers(r,'L g p rest'),r['guide'],r['order'],int(r['j']))
    dates = {key(r):r for r in table('dates')}
    survivors = {(key(r),*numbers(r,'hit t')):r for r in table('survival')}

    def inspect(m,ph,guide):
        L,g = m.L,m.g
        units = 2**L
        exp = Relation(m,guide)
        exp.check_images(word,summary,boards.pop((L,g,ph,code(guide))))
        targets = m.here

        @cache
        def met(u,v,t):
            # Count words at their FIRST equal pair, then all possible suffixes.
            total = 0
            for i,j in zip(exp.moves[u],exp.moves[v]):
                if i==j:
                    total += 6**(t-1)
                elif t>1:
                    total += met(i,j,t-1) if i<j else met(j,i,t-1)
            return total

        for order,edges in zip(MENU,exp.graph):
            from_root = {u:orbit(u,edges) for u in exp.first}
            for p,rest,target,D,blocked,start in m.starts:
                tracks = [from_root[n] for n in start]
                skip = max(a for a,b,c,d in tracks)
                loop = lcm(*(b for a,b,c,d in tracks))
                aligned = tuple(c[(skip-a)%b] for a,b,c,d in tracks)
                apart = int(aligned[0]!=aligned[4])
                wash = int(tracks[0][3]==tracks[4][3]==m.all)
                hist[L,g,skip,loop,apart,wash] += units
                if not apart or not wash:
                    continue
                hits = {}
                visible = []
                for k in range(skip,skip+loop):
                    state = [c[(k-a)%b] for a,b,c,d in tracks]
                    f,x,y,z,n = state
                    visible.append((f,n))
                    j = targets[f]
                    if (j not in blocked and j not in (targets[x],targets[y],targets[z],targets[n])
                            and m.on_path(D,f)==m.on_path(D,n)):
                        hits.setdefault(j,[]).append(k-skip)
                if not hits:
                    continue
                meet = exp.force(order,start[0],start[-1])
                same = tracks[0][2][0] in tracks[4][2]
                for j,times in hits.items():
                    c = FORMS[j!=target]
                    every = int(len(times)==loop)
                    cuts[L,g,c,loop,len(times),meet] += units
                    for h,(u,v) in enumerate(visible):
                        gap = difference([(s&1) for s in m.states[u]],[(s&1) for s in m.states[v]]) if h in times else -1
                        q = difference(edges[u][2],edges[v][2])
                        r = difference(edges[u][3],edges[v][3])
                        bills[L,g,c,every,loop,gap,q,r] += units
                    canon = code(guide[x^target] for x in range(4))
                    k = L,g,p,rest,canon,code(order),j^target
                    row = dates.pop(k)
                    alone_N = any(targets[s]==j for s in tracks[4][2])
                    also = any(targets[s]==j for i in (1,2,3) for s in tracks[i][2])
                    assert numbers(row,'weight skip period same_cycle N_ever alt_ever alone')==(
                        units,skip,loop,same,alone_N,also,not (alone_N or also))
                    assert row['claim']==c and tuple(map(int,row['hits'].split()))==tuple(times)
                    for h in times:
                        u,v = visible[h]
                        for t in READ:
                            info = survivors.pop((k,h,t))
                            left = 6**t-met(u,v,t)
                            assert numbers(info,'last low high denominator')==(t,left,left,6**t)
        met.cache_clear()

    for L in (3,4):
        for g in (2,3):
            for ph,m in references(L,g):
                for q in product(SOURCES,repeat=4):
                    if set(q)==set(SOURCES):
                        inspect(m,ph,q)
            print('Checked cycles, traffic and erasure in',L,'layers with idle limit',g,flush=True)
    assert not boards and not dates and not survivors
    for h,row in enumerate(erasure):
        assert numbers(row,'round remaining excess')==(h+1,summary[h,0],summary[h,1])
    assert hist=={numbers(r,'L g skip period apart wash'):int(r['cases']) for r in table('cycles')}
    assert cuts=={(*numbers(r,'L g'),r['claim'],*numbers(r,'period hits replay_meets')):int(r['cases'])
                  for r in table('cut')}
    assert bills=={(*numbers(r,'L g'),r['claim'],*numbers(r,'every period gap changed_return changed_final')):
                   int(r['rounds']) for r in table('rerouting')}


def summaries():
    rows = list(table('dates'))
    dates = Counter()
    for r in rows:
        L,g,period = numbers(r,'L g period')
        val = int(r['weight'])
        hits = len(r['hits'].split())
        k = L,g,r['claim']
        dates[k,'some'] += val
        dates[k,'every'] += val*(hits==period)
        dates[k,'mean'] += Fraction(val*hits,period)
    counts = Counter()
    for r in table('cycles'):
        k = numbers(r,'L g')
        a,b,n = numbers(r,'apart wash cases')
        for name,num in zip(('worlds','apart','apart_and_wash'),(n,n*a,n*a*b)):
            counts[k,name] += num
    for r in table('return'):
        L,g = numbers(r,'L g')
        c = r['claim']
        for name in ('worlds','apart','apart_and_wash'):
            assert int(r[name])==counts[(L,g),name]*(1+(c=='other'))
        for name in ('some','every','mean'):
            assert Fraction(r[name])*(int(r['worlds']) if name=='mean' else 1)==dates[(L,g,c),name]
    rates = Counter()
    for r in table('survival'):
        k = tuple(r[x] for x in ('L','g','p','rest','guide','order','j'))
        rates[k,int(r['t'])] += Fraction(int(r['low']),int(r['denominator']))
    for r in table('forget'):
        stats = Counter()
        for x in rows:
            if x['claim']!=r['claim'] or r['L'] not in ('all',x['L']) or r['g'] not in ('all',x['g']):
                continue
            k = tuple(x[y] for y in ('L','g','p','rest','guide','order','j'))
            n = int(x['weight'])
            stats['cases'] += n
            for a in ('same_cycle','N_ever','alt_ever','alone'):
                stats[a] += n*int(x[a])
            for t in READ:
                stats[t] += Fraction(n,len(x['hits'].split()))*rates[k,t]
        for a in ('cases','same_cycle','N_ever','alt_ever','alone'):
            assert stats[a]==int(r[a])
        for t in READ:
            if stats['cases']:
                assert stats[t]/stats['cases']==Fraction(r['low'+str(t)])==Fraction(r['high'+str(t)])
                assert not Fraction(r['censored'+str(t)])
            else:
                assert r['low'+str(t)]=='-'


def check():
    summaries()
    values()
    print('Five-way cycles checked via separate orbits. Universal erasure certified.',flush=True)
