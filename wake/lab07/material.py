"""Pure reconstruction. Directions are physical unless marked local."""
from collections import Counter
from random import Random
from functools import lru_cache
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from afterlight import world as w, metrics

def sign(x): return (x>0)-(x<0)
def rng(*args): return Random(str(args))
def flip(*args): return rng(*args).choice([-1,1])
def positions(path):
    x=0
    yield x
    for d in path:
        assert d in (-1,1)
        x+=d
        yield x
def stamp(path): return Counter(list(positions(path))[1:])
def side(path): return sign(sum(map(sign,list(positions(path))[1:])))
def opening(s): return [flip(s,'mark')]*5
def value(s,x,c):
    return 20-abs(abs(x)-(4+s%3))*2+3*min(c[x],4)+min(c[x-1]+c[x+1],4)
@lru_cache(None)
def old(s,g): return w.steps(s,g)
def act(s,g,x): return old(s,g)[x%882]
def read(s,g,h,path):
    x=sum(path)
    if isinstance(h,int):return w.dose(act(s,g,x),h,g==1)
    return value(s,x,stamp(h)+stamp(path))
def describe(s,g,h,p):
    xs=list(positions(p))
    ys=[read(s,g,h,p[:i]) for i in range(len(xs))]
    out=dict(path=p,readings=ys,x=xs[-1],yield_end=ys[-1],used_peak=ys[-1]==max(ys))
    if isinstance(h,int):
        a=act(s,g,xs[-1])
        out.update(incident=h,send=a[1])
        if g>1:
            out.update(metrics.row(s,h,a,'K'))
            out['seen']=any(act(s,g,x) in metrics.winners(h) for x in xs)
            out['found_new']=any(metrics.row(s,h,act(s,g,x),'K')['novel'] for x in set(xs))
    else:
        diff=[i for i,y in enumerate(ys) if y!=read(s,g,[],p[:i])]
        t=diff[0] if diff else None
        out.update(contact=t,pre=p if t is None else p[:t],end=sign(xs[-1]),
                   turn=bool(t and t<len(p) and p[t]!=p[t-1]) if t is not None and t<len(p) else None,
                   trace=side(p),gain=ys[-1]-read(s,g,[],p),on_mark=bool(stamp(h)[xs[-1]]))
    return out
def setup(k,records):
    s=int(k[:2]); b=k[2]
    if s==71:return s,1 if b=='O' else 2,records['71O']['send'] if b=='K' else int(b=='F'),1
    h=[] if b in 'OB' else opening(s) if s==83 else records[str(s)+('K' if b=='T' else 'O')]['path']
    return s,dict(O=1,T=3).get(b,2),[-d for d in h] if b=='M' else h,flip(s,b,'body')
