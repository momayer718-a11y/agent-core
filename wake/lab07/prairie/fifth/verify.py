"""Offline read-only audit. Independent solver, then a separate byte-for-byte replay."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product, combinations_with_replacement
from pathlib import Path
import json
import random

if not __debug__:
    raise RuntimeError('Run without optimization')


def data(name):
    with Path(__file__).with_name(name+'.jsonl').open() as f:
        return [json.loads(s) for s in f]


def same(actual, expected):
    assert json.loads(json.dumps(actual)) == expected, (actual,expected)


def bump(v,i,k=1):
    return v[:i]+(v[i]+k,)+v[i+1:]


def land(v,i,right=False,line=False,freeze=False):
    n = len(v)
    if not freeze:
        while True:
            j = i
            for step in ((1,-1) if right else (-1,1)):
                t = i+step
                if line and not 0 <= t < n:
                    continue
                if v[t%n] < v[j]:
                    j = t%n
            if v[i]-v[j] < 2:
                break
            i = j
    return bump(v,i),i


def shadow(v,i,line=False):
    return [j for j in range(i if line else len(v)) if j != i
            and v[j]-v[i] >= (3*((i-j)%len(v))+4)//5]


@lru_cache(50000)
def sun(v,line=False):
    # Each column sends its own shadow forward until even height 1 is clear.
    n = len(v)
    loss = [int(z>0) for z in v]
    for j,z in enumerate(v):
        stop = min(n-j if line else n,1+5*(z-1)//3)
        for d in range(1,stop):
            i = (j+d)%n
            if loss[i] and 5*(z-v[i]) >= 3*d:
                loss[i] = 0
    return tuple(z-d for z,d in zip(v,loss))


def tests(v,c,t,line=False):
    if not v[t] or shadow(v,t,line) != [c]:
        return None
    u = bump(v,c,-1)
    if shadow(u,t,line):
        return None
    return [i for i in range(len(v)) if i!=c and shadow(bump(u,i),t,line)]


def valid(a,b,line=False):
    assert all(x-y in (0,1) and y>=0 for x,y in zip(a,b))
    for v in a,b:
        assert all(abs(v[i]-v[i-1])<=2 for i in range(int(line),len(v)))


def outcome(v,c,t,feed,right=False,line=False,dark=False,freeze=False):
    n = len(v)
    start = (t+1+(n-(t-c)%n)//2)%n if line else 0
    a = v[start:]+v[:start]
    c = (c-start)%n
    b = bump(a,(t-start)%n,-1)
    first = back = seen = 0
    valid(a,b,line)
    for k,w in enumerate(feed):
        for j,i in enumerate(w):
            old = a[c]-b[c]
            a,x = land(a,(i-start)%n,right,line,freeze)
            b,y = land(b,(i-start)%n,right,line,freeze)
            if x!=y:
                valid(a,b,line)
                first = first or (9*k+j+1)
                if not back and c in (x,y):
                    back = (9*k+j+1)*(1 if x==c else -1)
                    assert (back<0) == bool(old)
                    assert old==0 or seen
        if not dark:
            a,b = sun(a,line),sun(b,line)
            if not freeze:
                valid(a,b,line)
            if not back and not seen and a[c]!=b[c]:
                seen = 9*(k+1)
    return [first,back,a[c]-b[c],sum(a)-sum(b),seen]


def survey(s,second):
    rng = random.Random(s)
    feed = [[rng.randrange(12) for _ in range(9)] for _ in range(60)]
    h = (0,)*12
    nonempty = shaded = 0
    entries = []
    for k,w in enumerate(feed[:48]):
        for i in w:
            h,_ = land(h,i)
        out = sun(h)
        for t,z in enumerate(h):
            if not z:
                continue
            nonempty += 1
            src = shadow(h,t)
            assert bool(src) == (out[t]==z)
            if not src:
                continue
            shaded += 1
            c = src[0]
            d = (t-c)%12
            if len(src)>1 or d<2:
                continue
            swaps = tests(h,c,t)
            if swaps is None or (second and swaps):
                continue
            if not swaps:
                assert (3*d+4)//5 == (3*d+1)//5
            args = (out,c,t,feed[k+1:k+13])
            if second:
                entries.append([k+1,c,t,outcome(*args),outcome(*args,right=True),
                                outcome(*args,dark=True),outcome(*args,line=True),
                                outcome(*args,right=True,line=True)])
            else:
                entries.append([k+1,c,t,swaps,outcome(*args)[:4],outcome(*args,dark=True)[:4],
                                outcome(*args,freeze=True)[:4]])
        h = out
    return [s,entries] if second else [s,nonempty,shaded,entries]


def chain(v):
    a = sun(v,True)
    return a,bump(a,4,-1)


def step(pair,i,right):
    a,b = pair
    if i==5:
        return (sun(a,True),sun(b,True)),0
    u,x = land(a,i,right,True)
    v,y = land(b,i,right,True)
    return (u,v),int(x==1)-int(y==1)


def shortest(right,row):
    seeds = set()
    eligible = count = 0
    for v in product(range(5),repeat=7):
        if v[1]!=3 or v[4]!=1 or max(abs(x-y) for x,y in zip(v,v[1:]))>2:
            continue
        eligible += 1
        if tests(v,1,4,True)==[]:
            count += 1
            seeds.add(chain(v))
    assert [eligible,count,len(seeds)] == row[:3]
    initial = seeds
    for idx,(n,edges,size,hits,example) in enumerate(row[3]):
        assert n == len(seeds) and edges==7*n
        nxt = set()
        cnt = 0
        for a,b in seeds:
            for i in range(7):
                u,x = land(a,i,right,True)
                v,y = land(b,i,right,True)
                if (x==1)!=(y==1):
                    assert x==1
                    cnt += 1
                else:
                    nxt.add((u,v))
        assert (len(nxt),cnt)==(size,hits)
        assert bool(cnt)==bool(example)==(idx==len(row[3])-1)
        if example:
            h,build,w = example
            v = (0,)*7
            for j in build:
                v,_ = land(v,j,right,True)
            assert list(v)==h and chain(v) in initial
            a,b = chain(v)
            assert len(w)==idx+1
            for pos,i in enumerate(w):
                a,x = land(a,i,right,True)
                b,y = land(b,i,right,True)
                assert int(x==1)-int(y==1)==int(pos==idx)
        seeds = nxt
    assert len(row[3])==7


def bypass(right,rows):
    origin = chain((2,3,1,0,1,0,0))
    old = set()
    current = {origin}
    for j,row in enumerate(rows):
        old |= current
        new = set()
        neg = pos = merge = 0
        for node in current:
            for i in range(6):
                child,e = step(node,i,right)
                if e:
                    neg += e<0
                    pos += e>0
                elif child[0]==child[1]:
                    merge += 1
                else:
                    new.add(child)
        n = 6*len(current)
        current = new-old
        assert row[:-1]==[n,neg,pos,merge,n-neg-pos-merge-len(current),len(current)]
        assert bool(neg)==bool(row[-1])==(j==len(rows)-1)
    w = rows[-1][-1]
    assert len(w)==len(rows)
    for j,i in enumerate(w):
        origin,e = step(origin,int(i) if i!='S' else 5,right)
        assert e == -int(j+1==len(w))


def first_parts():
    first,second,cyc = data('first'),data('second'),data('cycle')
    assert (len(first),len(second),len(cyc))==(256,514,6)
    for j,row in enumerate(first):
        same(survey(51000+j,False),row)
    print('first 256 OK',flush=True)
    for j,row in enumerate(second[:512]):
        same(survey(52000+j,True),row)
    for tie in (0,1):
        shortest(tie,second[512+tie])
        bypass(tie,cyc[tie])
    print('second 512 and both path searches OK',flush=True)


@lru_cache(40000)
def grain(v,i,tie):
    return land(v,i,tie)


def turn(v,word,tie):
    path = []
    for i in word:
        v,x = grain(v,i,tie)
        path.append(x)
    return sun(v),tuple(path),v


def loop(pair,word,tie):
    log = []
    past = []
    a,b = pair
    for k in range(97):
        if a==b:
            return ('merge',k,0,0,0),('merge',0,False,False,0,False),None
        for j in range(k-1,-1,-1):
            u,v = past[j]
            dz = b[0]-v[0]
            if dz<0 or (dz and any(0 in line[3] for line in log[j:])):
                continue
            if all(i-h==dz for i,h in zip(a+b,u+v)):
                break
        else:
            past.append((a,b))
            a,x,va = turn(a,word,tie)
            b,y,vb = turn(b,word,tie)
            assert all(i-h in (0,1) for i,h in zip(a,b))
            log.append((x,y,va,vb,a,b))
            continue
        p = k-j
        chunk = log[j:]
        at = int(any((i==0)!=(h==0) for x,y,*_ in chunk for i,h in zip(x,y)))
        moving = any(s[0]!=s[1] for s in chunk)
        if moving:
            kind = 'live'
        else:
            kind = 'layer' if all(i-h==1 for i,h in zip(a,b)) else 'quiet'
        desc = kind,j,p,dz,at
        if not moving:
            return desc,(kind,at,False,False,0,False),None
        X,Y = [tuple(row[r] for row in chunk) for r in (0,1)]
        phase = any((Y+Y)[i:i+p]==X for i in range(p))
        flow = [0]*6
        again = False
        for x,y,pre,pre2,after,after2 in chunk:
            for i in range(6):
                flow[i] += pre[i]-after[i]-(pre2[i]-after2[i])
            again |= tests(pre,0,3)==[]
        assert flow == [sum(x.count(i)-y.count(i) for x,y,*_ in chunk) for i in range(6)]
        info = kind,at,phase,any(flow),flow[0],again
        base = u+v
        free = all(0 not in r[3] for r in chunk)
        key = tuple(i-min(base) for i in base) if free else base
        return desc,info,((tie,len(word),p,dz,free,key),(word,base,j,flow[0]))
    raise AssertionError('no certificate')


def rows(hist):
    return [list(k)+[v] for k,v in sorted(hist.items())]


def periodic():
    archive = data('cycle')
    rates = data('rates')
    assert len(rates)==8
    beds = set()
    for positions in combinations_with_replacement(range(6),9):
        h = tuple(positions.count(i) for i in range(6))
        if max(abs(h[i]-h[i-1]) for i in range(6))<=2 and tests(h,0,3)==[]:
            beds.add(h)
    same(sorted(beds),archive[2])
    h, = beds
    for tie in (False,True):
        v = (0,)*6
        for i in (0,1,3,4,5,0,4,5,0):
            v,_ = land(v,i,tie)
        assert v == h
    a = sun(h)
    origin = a,bump(a,3,-1)
    groups = defaultdict(list)
    for tie in (False,True):
        for m in (4,5,6):
            cases,all_words,uniform = Counter(),Counter(),Counter()
            example = {}
            for word in product(range(6),repeat=m):
                desc,info,item = loop(origin,word,tie)
                cases[desc] += 1
                all_words[info] += 1
                example.setdefault((desc[0],desc[-1]),word)
                if len(set(word))==6:
                    uniform[info] += 1
                if item:
                    group,entry = item
                    groups[group].append((entry,info[1]))
            if not tie:
                same([h,m,rows(cases),rows(example)],archive[m-1])
            same([tie,m,rows(all_words),rows(uniform)],rates[3*tie+m-4])
    print('periodic inputs, both tie orders OK',flush=True)
    totals = Counter()
    picks = []
    for g,candidates in groups.items():
        for level in range(3):
            representatives = {}
            for entry,touches in candidates:
                w,_,_,bias = entry
                if level==1 and not touches or level==2 and not bias:
                    continue
                tag = bias>0 if level==2 else None
                representatives.setdefault((tag,tuple(sorted(w))),entry)
            pairs = []
            for sign in {x[0] for x in representatives}:
                eligible = sorted(v for k,v in representatives.items() if k[0]==sign)
                if len(eligible)>1:
                    pairs.append(tuple(eligible[:2]))
            if pairs:
                totals[g[0],level] += 1
                l,r = min(pairs)
                picks.append((-level,g[0],g[1],l[0],r[0],g,l,r))
    order,tie,m,w,z,group,left,right = min(picks)
    same([-order,group,left,right,rows(totals)],rates[-2])
    anchor = left[1][:6],left[1][6:]
    for word in (w,z):
        a,b = anchor
        diff = 0
        for _ in range(4):
            a,x,pre = turn(a,word,tie)
            b,y,pre2 = turn(b,word,tie)
            assert min(pre2)>0
            diff += x.count(0)-y.count(0)
        assert diff==-1 and a+b==tuple(i+2 for i in sum(anchor,()))
    effects = Counter()
    witness = {}
    for extra in product(range(6),repeat=m):
        pair = tuple(turn(v,extra,tie)[0] for v in anchor)
        desc,info,_ = loop(pair,w,tie)
        key = desc[0],desc[-1],info[4]
        effects[key] += 1
        witness.setdefault(key,extra)
    same([[*key,effects[key],witness[key]] for key in sorted(effects)],rates[-1])
    print('block pair and all 46656 shocks OK')


def reproduce():
    import io
    import runpy
    from contextlib import redirect_stdout
    for source,name in [('dune','first'),('boundary','second'),('cycles','cycle'),('rates','rates')]:
        output = io.StringIO()
        with redirect_stdout(output):
            runpy.run_path(source+'.py',run_name='__main__')
        assert output.getvalue().encode() == Path(name+'.jsonl').read_bytes(),name
        print(name,'byte replay OK',flush=True)


if __name__ == '__main__':
    first_parts()
    periodic()
    reproduce()
    print('verified')
