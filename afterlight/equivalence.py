"""When can an anonymous K world impersonate a scrambled world?
No part of this calculation is used for allocation, intervention or reward.
"""
from collections import Counter
from . import world as w,metrics as m
from .surface import dump,require

V={a:tuple(w.dose(a,e) for e in w.STATES) for a in w.ACTIONS}
PEAKS=set().union(*(m.winners(e) for e in w.STATES))
ORIGINAL=Counter((V[a],a[1]) for a in w.ACTIONS)
TRIPLES=Counter((e,y,a[1]) for a,p in V.items() for e,y in enumerate(p))


def replace(b):
    # A different anonymous placement of the same matter under K. Unproductive rows do not move.
    return {x:(x[0],w.transmit(b,x,'D')) if w.ROWS[x[0]][0]>=6 else x for x in w.ACTIONS}


def coupling(b):
    alt=replace(b)
    require(set(alt.values())==set(w.ACTIONS),'not a permutation')
    require(all(V[x]==V[z] for x,z in alt.items()),'a preview changed')
    require(all(w.transmit(b,x,'D')==w.transmit(b,alt[x],'K') for x in PEAKS),
            'detectable by optimal choice')
    # The completely flat founder's body can permute all seven outcomes within each row.
    flat={(j,w.transmit(b,(j,c),'D')) for j,c in w.ACTIONS}
    require(flat==set(w.ACTIONS),'founder not exchangeable')
    return len(PEAKS)


def cover(b,k):
    after={a:w.transmit(b,a,k) for a in w.ACTIONS}
    observed=Counter((V[a],y) for a,y in after.items())
    matched=sum((observed & ORIGINAL).values())
    peak=Counter((V[a],after[a]) for a in PEAKS)
    eligible=sum((peak & ORIGINAL).values())
    impossible=Counter()
    for e in w.STATES:
        impossible[e]=sum((e,V[x][e],y) not in TRIPLES for x,y in after.items())
    return dict(full=matched,rich=eligible,incompatible_by_input=dict(impossible))


def evidence(e,score,y):
    return dict(incoming=e,value=score,outgoing=y,possible=TRIPLES[e,score,y],
                permitted=sorted({v for q,v,z in TRIPLES if q==e and z==y}))


def proof():
    require(len(PEAKS)==12 and PEAKS==set(m.winners(1)),'eligibility')
    details={}
    for b in range(1,37):
        require(coupling(b)==12,'symmetry broken')
        details[b]={k:cover(b,k) for k in w.BRANCHES}
    summary={}
    for k in w.BRANCHES:
        records=[d[k] for d in details.values()]
        full=[r['full'] for r in records]
        summary[k]=dict(full=sum(full),bounds=[min(full),max(full)],
                        max_set=dict(Counter(r['rich'] for r in records)),
                        single_mismatch=sum(sum(r['incompatible_by_input'].values()) for r in records))
    pairs=[(3,6),(6,3),(4,5),(5,4)]
    misses=[evidence(e,64,q) for e,q in pairs]
    require(all(not item['possible'] and item['permitted']==[2,8,32,128,512] for item in misses),
            'false certificate')
    require(evidence(6,64,6)['possible']>0,'ambiguity example changed')
    return dict(rows=details,summary=summary,terminal_set=sorted(PEAKS),
                examples=misses,unresolved=evidence(6,64,6))


def departures(h):
    # Only generation two actually has a varying input and a live successor.
    totals=Counter()
    conflicts=[]
    for key,r in sorted(h.items()):
        c=r['case']
        if w.phase(c['gen'])!=2:
            continue
        act=w.action(r)
        branch=c['task']
        if act is None:
            totals[branch+'-absent']+=1
            continue
        totals[branch]+=1
        q=w.consequence(r)[branch]
        e=c['incident']
        v=r['answer']['score']
        require(v==V[act][e],'wrong observation')
        if branch=='D' and v==max(r['view']['dust']):
            require((V[act],q) in ORIGINAL,'optimal D without counterpart')
        if branch=='K':
            require((V[act],q) in ORIGINAL,'unmatched K')
        if (V[act],q) not in ORIGINAL:
            conflicts.append(dict(id=key,arm=branch,first_screen_alone_enough=False,
                    triple_alone=(e,v,q) not in TRIPLES,**evidence(e,v,q)))
    return dict(counts=dict(totals),marginal=dict(Counter(q['arm'] for q in conflicts)),
                triplet=dict(Counter(q['arm'] for q in conflicts if q['triple_alone'])),
                conflicts=conflicts)


if __name__=='__main__':
    print(dump(proof()))
