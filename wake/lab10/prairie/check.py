"""Byte replay, then check the physical ledger independently."""
from pathlib import Path
import csv
import os
import tempfile
from collections import Counter,defaultdict
from random import Random
import run
import hold

def meter(g,scene,a):
    l,r,o,*bits = map(int,g)
    fuel = 48
    gross = mask = 0
    for t,(x,y) in enumerate(scene):
        pairs = [None,x or None,y or None]
        key = (pairs[l],pairs[r])
        fire = False
        if None not in key and fuel:
            fuel -= 1
            fire = bits[[(-1,-1),(-1,1),(1,-1),(1,1)].index(key)]
        if (o==3 and fire) or (o==1 and x==1) or (o==2 and y==1):
            mask += 2**t
            gross += a*x+y-1
    return [5*gross+fuel-48,48-fuel,mask.bit_count(),mask]

def rows(name):
    with open(name) as f:
        yield from csv.DictReader(f)

root = Path.cwd()
with tempfile.TemporaryDirectory(dir=root) as d:
    try:
        os.chdir(d)
        run.discovery()
        hold.test()
        for file in ['steps.csv','freeze.json','hold.csv']:
            assert Path(file).read_bytes()==(root/file).read_bytes()
    finally:
        os.chdir(root)

last = {}
seen = Counter()
for row in rows('steps.csv'):
    seed,phase,t,h,j,delta = (int(row[k]) for k in 'seed phase step arm locus delta'.split())
    if phase==t==h==0:
        r = Random(seed)
        start = ''.join(str(r.randrange(k)) for k in run.RADIX)
        last = {0:start,1:start}
    if h==0:
        locus = r.randrange(7)
        shift = r.randrange(1,run.RADIX[locus])
        scene = run.field(r)
    assert (locus,shift)==(j,delta)
    p,m = row['parent'],row['mutant']
    assert last[h]==p and sum(u!=v for u,v in zip(p,m))==1
    assert (int(m[j])-int(p[j]))%run.RADIX[j]==delta
    a = [1,4,1][phase]
    b,c = meter(p,scene,a),meter(m,scene,a)
    assert [b[0],c[0]]==[int(row['before']),int(row['after'])]
    take = h or c[0]>=b[0]
    g = m if take else p
    assert int(row['take'])==take and row['retained']==g
    assert (c if take else b)[1:3]==[int(row['used']),int(row['open'])]
    if not h and seed in (10100,10116) and g[:3]!=p[:3]:
        print(seed,phase,t,p,g,b[0],c[0])
    last[h] = g
    seen[seed,h,phase]+=1
assert len(seen)==192 and set(seen.values())=={60}

scores = defaultdict(dict)
for row in rows('hold.csv'):
    s,t = int(row['source']),int(row['field'])
    name = row['variant']
    ports = {10100:'21',10116:'12'}[s]
    g = ports+'30001'
    conf = dict(original=g,fixed=g,empty='0000000',X='0010000',Y='0020000',
                low=ports+'30000',high=ports+'31111',wrong=ports[0]*2+'30001')
    values = meter(conf[name],run.field(Random(t)),1)
    assert values==[int(row[k]) for k in 'score5 used open mask'.split()]
    scores[s,t][name]=values[0]
assert len(scores)==128 and all(len(z)==8 for z in scores.values())
for s in (10100,10116):
    sample = [scores[s,t] for t in range(20100,20164)]
    for k in conf:
        print(s,k,sum(z[k] for z in sample)/320,sum(z['fixed']>z[k] for z in sample))
    print('negative',sum(z['fixed']<0 for z in sample))
print('OK')
