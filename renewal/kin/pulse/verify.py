"""Independently turn the sockets into machine names and retally every pair."""
from collections import Counter
from functools import lru_cache
from itertools import permutations

from . import draw, pages, world as w
from .surface import require,dump
from .. import graphs as g, oracle as o, verify as pv


@lru_cache(None)
def backwards(code,graph):
    wire=o.shape(code)
    # Socket pair appears once for a relay and twice for direct service.
    pairs=wire+o.unpack(o.reach(o.pack(wire)))
    table=[[int(g.sort2(i,j) in graph) for j in range(8)] for i in range(8)]
    hist=Counter()
    for machines in permutations(range(8)):
        q=list(machines)
        q[2],q[5]=q[5],q[2]
        x=sum(table[machines[a]][machines[b]] for a,b in pairs)
        y=sum(table[q[a]][q[b]] for a,b in pairs)
        hist[x,y]+=1
    return hist


@lru_cache(None)
def design():
    require((draw.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','draw changed')
    require(len(set(draw.order()))==80 and len({c['id'] for c in w.wave(1)})==80,'bad seats')
    for b,(q,t) in draw.cases().items():
        p=w.pairing(b)
        graph=[set(map(frozenset,t[k])) for k in ('left','right')]
        require(not pv.iso(*graph),'equivalent inputs')
        outcomes=sorted(map(int,t['hist']))
        for k,label in [('left','A'),('right','B')]:
            freq=backwards(q[3],g.edges(t[k]))
            rows=[[freq[i,j] for j in outcomes] for i in outcomes]
            require(sum(freq.values())==40320 and rows==p['raw'][label],'reassignment changed')
            require(all(sum(row)==t['hist'][str(i)] for i,row in zip(outcomes,rows)),'marginal drift')
        for mode in draw.MODES:
            views=[w.view(b,mode,a) for a in draw.ARMS]
            require(views[2]==views[3],'not an erased control')
            degrees=set()
            for view in views:
                v=view['table']
                require(set(view)=={'table','ports','cap'} and len(view['ports'])==len(outcomes)==len(v)
                        and all(len(z)==len(v) for z in v),'extra input')
                degrees.add((tuple(map(sum,v)),tuple(map(sum,zip(*v)))))
            require(len(degrees)==1,'different display margins')
        for a in draw.ARMS:
            require(w.view(b,'F',a)|dict(cap=True)==w.view(b,'C',a),'not just capacity')
    return True


def audit(history,strict=True):
    design()
    issued={u['id']:u for u in w.wave(1)}
    require(set(history)<=set(issued) and (not strict or len(history)==80),'wrong visits')
    require(sorted(t['info']['seq'] for t in history.values())==list(range(1,len(history)+1)),
            'missing sequence')
    for k,t in history.items():
        require(w.derive(issued[k],t['info'])==t,'drift')
    return dict(n=len(history),tries=sum(len(t['tests']) for t in history.values()))


if __name__=='__main__':
    print(dump(audit(pages.replay())))
