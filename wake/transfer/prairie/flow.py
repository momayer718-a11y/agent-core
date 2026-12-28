"""Run one registered cohort, or compare with its frozen rows."""
from random import Random
from pathlib import Path
import json, sys

groups = {'pilot': (31001,64), 'series': (32001,128), 'fork': (33001,128)}
eps = 1e-10

def sample(seed, i, fork):
    r = Random(seed)
    h = r.uniform(.05,1.5)
    if fork:
        cap = [r.uniform(1,8) for _ in range(3)]
        sill = [c*r.uniform(0,.65) for c in cap]
        k = [r.uniform(.05,.8) for _ in cap]
        p = r.uniform(.15,.85)
    else:
        cap = [r.uniform(1,8)]*2
        sill = [0,0]
        k = [r.uniform(.03,.45) for _ in cap]
        p = 1
    if i == 1:
        k[0] = 0
    return (h if i else 0), cap, sill, k, p

def run(seed,i,fork):
    h, cap, sill, k, p = sample(seed,i,fork)
    def evolve(x, inputs):
        out, loss = [], 0
        for u in inputs:
            free = [max(0,v-t) for v,t in zip(x,sill)]
            q = [min(v,a*v**(2 if fork else 1)) for v,a in zip(free,k)]
            inc = [u,p*q[0]] + ([(1-p)*q[0]] if fork else [])
            raw = [v-d+b for v,d,b in zip(x,q,inc)]
            y = list(map(min,raw,cap))
            waste = sum(raw)-sum(y)
            assert all(0<=v<=c for v,c in zip(y,cap))
            assert waste>=-eps and abs(sum(x)+u-sum(y)-waste-sum(q[1:]))<eps
            out.append(sum(q[1:]))
            x, loss = y, loss+waste
        return x,out,loss
    feed = [h]*8+[h/4]*8
    history = [evolve([0]*len(cap),seq) for seq in (feed,feed[::-1])]
    a,b = [t[0] for t in history]
    avg = [(x+y)/2 for x,y in zip(a,b)]
    row = dict(seed=seed,params=[h,cap,sill,k,p],states=[a,b],
               spill=[t[2] for t in history])
    for mode,pair in [('keep',(a,b)),('mean',(avg,avg)),('cut',([0]+a[1:],[0]+b[1:]))]:
        traces = [evolve(x,[0]*24)[1] for x in pair]
        if mode=='mean':
            assert max(abs(x-y) for x,y in zip(*traces))<=eps
        row[mode] = [[sum(z[:4]),sum(z[12:]),sum(z)] for z in traces]
    return row

def score(row,mode):
    a,b = row[mode]
    e,l,_ = [(x-y)/(10*row['params'][0] or 1) for x,y in zip(a,b)]
    return e,l,e>=.02 and l<=-.02

def report(rows):
    counts = dict.fromkeys('zero flat fade reverse early late pass cut both no_spill_pass'.split(),0)
    for row in rows:
        e,l,ok = score(row,'keep')
        cut = score(row,'cut')[2]
        for key,flag in zip(counts,(
            all(t[2]==0 for t in row['keep']),max(abs(e),abs(l))<eps,
            e>=.02 and abs(l)<.02,e<=-.02 and l>=.02,e>=.02,l<=-.02,
            ok,cut,ok and cut,ok and max(row['spill'])<eps)):
            counts[key]+=flag
    print(len(rows),counts)

if __name__=='__main__':
    for name in sys.argv[1:]:
        start,n = groups[name]
        rows = [run(start+i,i,name=='fork') for i in range(n)]
        path = Path(__file__).with_name(name+'.jsonl')
        data = ''.join(json.dumps(row,separators=(',',':'))+'\n' for row in rows)
        if path.exists():
            assert path.read_text()==data
        else:
            with path.open('x') as f:
                f.write(data)
        print(name,end=' ')
        report(rows)
