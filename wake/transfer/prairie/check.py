"""Independent decimal replay. Compute each branch from a complete upstream tape."""
from decimal import Decimal as D, getcontext
from pathlib import Path
import json, random

getcontext().prec = 40
tol = D('1e-10')
def match(x,y):
    if isinstance(x,list):
        assert len(x)==len(y)
        for a,b in zip(x,y):
            match(a,b)
    else:
        assert abs(x-y)<tol

for file,first,size in [('pilot',31001,64),('series',32001,128),('fork',33001,128)]:
    fork = file=='fork'
    rows = Path(__file__).with_name(file+'.jsonl').read_text().splitlines()
    assert len(rows)==size
    wins = [0]*3
    for j,line in enumerate(rows):
        row = json.loads(line,parse_float=D)
        assert row['seed']==first+j
        draw = random.Random(first+j).random
        def pick(lo,hi):
            return D(str(lo))+(D(str(hi))-D(str(lo)))*D(draw())
        h = pick(.05,1.5) if j else pick(.05,1.5)*0
        c = [pick(1,8) for _ in range(3)] if fork else [pick(1,8)]*2
        t = [v*pick(0,.65) for v in c] if fork else [0,0]
        k = [pick(.05,.8) if fork else pick(.03,.45) for _ in c]
        if j==1:
            k[0]=0
        p = pick(.15,.85) if fork else D(1)
        match([h,c,t,k,p],row['params'])
        def tank(i,x,feed):
            tape,spill = [],D(0)
            for u in feed:
                d = max(x-t[i],D(0))
                q = min(d,k[i]*d*d) if fork else x*k[i]
                y = x+u-q
                excess = max(D(0),y-c[i])
                spill+=excess
                assert 0<=y-excess<=c[i]+tol and q>=0
                x = y-excess
                tape.append(q)
            return x,tape,spill
        def chain(state,feed):
            root,tape,spill = tank(0,state[0],feed)
            end = [root]
            total = [D(0)]*len(feed)
            for i in range(1,len(c)):
                x,stream,w = tank(i,state[i],[a*(p if i==1 else 1-p) for a in tape])
                end.append(x)
                spill+=w
                total = [a+b for a,b in zip(total,stream)]
            match(sum(state)+sum(feed),sum(end)+sum(total)+spill)
            return end,total,spill
        histories = [chain([D(0)]*len(c),[a]*8+[b]*8) for a,b in [(h,h/4),(h/4,h)]]
        states = [z[0] for z in histories]
        match(states,row['states'])
        match([z[2] for z in histories],row['spill'])
        avg = [(a+b)/2 for a,b in zip(*states)]
        for idx,mode in enumerate(('keep','mean','cut')):
            totals = []
            for state in states:
                start = [state,avg,[D(0)]+state[1:]][idx]
                z = chain(start,[D(0)]*24)[1]
                totals.append([sum(z[:4]),sum(z[-12:]),sum(z)])
            match(totals,row[mode])
            a,b = totals
            wins[idx]+=bool(h and a[0]-b[0]>=h/5 and b[1]-a[1]>=h/5)
            if idx==1 or j<2:
                match(a,b)
    print(file,size,wins)
