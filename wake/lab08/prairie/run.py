"""Run from this directory with Python 3.14. Actions relative to early winner."""
import random, sys, csv, io, hashlib
from pathlib import Path
from itertools import product
from collections import Counter

def simulate(seed, d, b, side, arm):
    rng = random.Random(seed)
    early = (4,4) if arm == 'neutral' else (8,0)
    prices = [early]*4 + [(2,2)]*4
    for _ in range(16):
        j = rng.randint(-2,2)
        prices.append((j-d,j+b))
    scores = [0,0]
    path = ''
    gain = regret = 0
    for t, pair in enumerate(prices):
        p = pair[::side]
        if arm == 'reset' and t == 8:
            scores = [0,0]
        if t == 8:
            start = scores[:]
        scores = list(p) if arm == 'now' else [(3*x+y)/4 for x,y in zip(scores,p)]
        if t >= 8 and arm == 'main':
            n = t-7
            for i in range(2):
                total = start[i]*3**n + sum(prices[8+k][::side][i]*4**k*3**(n-k-1) for k in range(n))
                assert total == scores[i]*4**n
        a,c = scores[::side]
        action = '-' if max(a,c)<=0 else '=' if a==c else 'O' if a>c else 'N'
        path += action
        if t>=8:
            value = {'-':0,'=':sum(pair)/2,'O':pair[0],'N':pair[1]}[action]
            gain += value
            regret += max(0,*pair)-value
    q = path[8:]
    first = lambda chars: next((k for k,v in enumerate(q,1) if v in chars),None)
    return (path,len(q)-len(q.lstrip('O')),first('-'),first('N='),q[-1],gain,regret)

def batch(begin):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow('seed d b side arm path streak idle other last gain regret'.split())
    stats = Counter()
    for d,b in product((3,6,12),(-3,3)):
        rows = []
        for seed in range(begin,begin+32):
            cases = []
            for arm in ('main','neutral','reset','now'):
                for side in (1,-1):
                    row = simulate(seed,d,b,side,arm)
                    writer.writerow((seed,d,b,side,arm,*row))
                    if side==1:
                        cases.append(row)
                    else:
                        assert row==cases[-1]
                    stats[arm]+=1
            path,k,idle,other,last,g,r = cases[0]
            success = k>=2 and idle==k+1 and all(x[1]<2 for x in cases[1:])
            rows.append((k, idle,other,g,r,success,seed))
        print(d,b,Counter(x[0] for x in rows),sum(x[1]!=None for x in rows),
              sum(x[2]!=None for x in rows),sum(x[3] for x in rows),sum(x[4] for x in rows),
              sum(x[5] for x in rows),min(rows,key=lambda x:x[0]),max(rows,key=lambda x:x[0]))
    assert sum(stats.values())==1536
    return out.getvalue().encode()

if __name__=='__main__':
    assert __debug__
    for label,begin in [('discovery',801),('holdout',901)]:
        data = batch(begin)
        file = Path(label+'.csv')
        if sys.argv[1:]==[label]:
            with file.open('xb') as f:
                f.write(data)
        assert file.read_bytes()==data
        print(label,hashlib.sha256(data).hexdigest())
        if sys.argv[1:]==[label]:
            break
