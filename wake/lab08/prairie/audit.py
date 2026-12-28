"""Independent integer accounting in relative coordinates."""
import csv, random, itertools
from collections import defaultdict

assert __debug__
for name,start in [('discovery',801),('holdout',901)]:
    expected=set(itertools.product(range(start,start+32),[3,6,12],[-3,3],[1,-1],['main','neutral','reset','now']))
    totals=defaultdict(list)
    with open(name+'.csv') as f:
        for r in csv.DictReader(f):
            s,d,b,m=map(int,[r['seed'],r['d'],r['b'],r['side']])
            arm=r['arm']
            expected.remove((s,d,b,m,arm))
            rng=random.Random(s)
            x=y=money=best=0
            assert len(r['path'])==24
            for i,ch in enumerate(r['path']):
                if i<4:
                    a,c=(4,4) if arm=='neutral' else (8,0)
                elif i<8:
                    a=c=2
                else:
                    u=rng.randrange(-2,3)
                    a,c=u-d,u+b
                    money+=dict(O=2*a,N=2*c,**{'=':a+c,'-':0})[ch]
                    best+=2*max(0,a,c)
                if arm=='now' or (arm=='reset' and i==8):
                    x=y=0
                x,y=3*x+(a<<(2*i)),3*y+(c<<(2*i))
                assert {'O':x>max(y,0),'N':y>max(x,0),'=':x==y>0,'-':x<=0 and y<=0}[ch]
            p=r['path'][8:]
            assert money==2*float(r['gain']) and best-money==2*float(r['regret'])
            assert r['last']==p[-1]
            for key,chars in [('idle','-'),('other','=N')]:
                assert r[key]==min((str(p.index(z)+1) for z in chars if z in p),key=int,default='')
            k=len(list(itertools.takewhile(lambda z:z=='O',p)))
            assert k==int(r['streak'])
            if m==1 and b==-3:
                totals[d,arm].append((money/2,p,k))
    assert not expected
    for key,v in totals.items():
        print(name,key,sum(z[0] for z in v),sum(z[2]>=2 for z in v),sum(z[1].startswith('--') for z in v),set(z[1][-1] for z in v))
    print('extra loss',sum(x[0]<y[0] for x,y in zip(totals[3,'main'],totals[3,'neutral'])))
