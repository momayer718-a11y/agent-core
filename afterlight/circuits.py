"""Stitch the seven independent probes per seed. No actual fourth-generation visitors."""
from collections import Counter
from . import world as w,metrics as m,reference
from .surface import require


def find(mapping):
    require(len(mapping)==7 and all(type(i)==int and i in w.STATES for i in mapping),'bad map')
    circuits=set()
    for i in w.STATES:
        seen=[]
        while i not in seen:
            seen.append(i)
            i=mapping[i]
        ring=seen[seen.index(i):]
        j=ring.index(min(ring))
        circuits.add(tuple(ring[j:]+ring[:j]))
    return sorted(circuits)


def stitch(b,k,gen,h):
    selected=[]
    displayed=[]
    missed=[]
    differs=[]
    for e,t in enumerate(w.ROLES):
        r=h[w.key(gen,b,t)]
        require(r['case']['incident']==e,'question')
        a=w.action(r)
        first=reference.choices(r['view'])['first']
        alt=w.steps(b,2)[first]
        selected.append(w.transmit(b,a,k))
        displayed.append(w.transmit(b,alt,k))
        if a not in m.winners(e):
            missed.append(e)
        if a!=alt:
            differs.append(e)
    rings=find(selected)
    first_rings=find(displayed)
    lost=[v for v in rings if v not in first_rings]
    gained=[v for v in first_rings if v not in rings]
    via=[v for v in rings if len(v)>1 and 1 in v]
    if k in 'KD':
        for v in via:
            require(v[v.index(1)-1] in missed,'unpaid return')
    return dict(seed=b,arm=k,chosen=selected,mechanical=displayed,cycles=rings,
                same_map=selected==displayed,same_cycles=rings==first_rings,
                first_cycles=first_rings,lost=lost,gained=gained,through_one=via,
                different_actions=differs,nonpeak=missed)


def summarize(rows):
    def aggregate(rows):
        cycles=[v for r in rows for v in r['cycles']]
        long=[v for v in cycles if len(v)>1]
        short=[v[0] for v in cycles if len(v)==1]
        return dict(seeds=len(rows),fixed=dict(Counter(short)),fixed_total=len(short),
                    length=dict(Counter(map(len,long))),long=len(long),
                    through_one=sum(1 in v for v in long),
                    any_long=sum(any(len(v)>1 for v in r['cycles']) for r in rows),
                    identical=sum(r['same_map'] for r in rows),
                    same_cycles=sum(r['same_cycles'] for r in rows),
                    shared_long=sum(len(v)>1 and v in r['first_cycles'] for r in rows for v in r['cycles']),
                    nontrivial_fixed=sum(bool(x) for x in short))
    return {k:aggregate([r for r in rows if r['arm']==k]) for k in w.BRANCHES}


def group(a,h):
    return [stitch(b,k,w.waves(a)[-1],h) for b in w.seeds(a) for k in w.BRANCHES]
