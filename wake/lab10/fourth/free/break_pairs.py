"""Post hoc, zero visitors. Close each observed, actually used mixed pair separately."""
from itertools import product
from starts import (BLADES,DIES,ORDERS,RING,SIZE,TOOLS,apply,begin,close,mapping,require)
from meter import receipt,decode


def repair(w,m,g,rates,job,choice):
    """Force just that product's tool identity, leave all other legal products unchanged."""
    a,b=choice[job]
    candidates=[]
    p=w['pos']
    for t in RING:
        if t in w['closed']:
            continue
        target=p.copy()
        # A full table excludes all other tools. Every displaced tool can go loose.
        for k in TOOLS:
            if k in (a,b):
                target[k]=t
            elif p[k]==t:
                target[k]='x'
        args=[x for k in TOOLS if p[k]!=target[k] for x in (k,target[k])]
        candidates.append((len(args)//2,t,args))
    n,t,move=min(candidates)
    d=begin(w)
    for c in [['open'],['rush',*BLADES],['put',*move],['ship',*choice]]:
        require(apply(d,c),'illegal construction')
    bill=receipt(d,m,g,rates)
    require(0<n<=2 and bill['good']==6 and bill['waste']==bill['travel']==0 and
            d['moved']==n and decode(d['world'],m,g)['mixed']['usable'],'unattainable')
    # An incorrect item costs at least 80. Any nonlocal charged product costs
    # at least 4. The construction meets the forced product's lower bound.
    return dict(pair=a+b,minimum=n,move=move)


def broken(openings,states,rows):
    for o,r,raw in zip(openings,states,rows,strict=True):
        if o['arm'] not in 'LB':
            continue
        g=o['g']
        m=mapping(o['seed'])
        w=r['world']
        p=w['pos']
        used=r['changes']['mixed']['used_new']
        require(len(used)==2 and r['end']['mixed']['usable'],'no two live supports')
        for pair in used:
            site=p[pair[0]]
            require(site==p[pair[1]]!='x','not an occupied pair')
            after=close(w,site)
            rem=decode(after,m,g)['mixed']
            choices=raw['calls'][-1][1:]
            job=choices.index(pair)
            v,n=ORDERS[g][2][job]
            require(o['rates'][job]==1 and n>=4,'tariff')
            alt,=[k+j for k,j in product(BLADES,DIES) if m[k]+SIZE[j]==v and k+j!=pair]
            flipped=choices.copy()
            flipped[job]=alt
            original=repair(after,m,g,o['rates'],job,choices)
            other=repair(after,m,g,o['rates'],job,flipped)
            yield dict(slot=o['slot'],site=site,target=v,before=r['end']['mixed']['h'],
                       left=rem['h'],usable=rem['usable'],original=original,alternative=other,
                       gap=original['minimum']-other['minimum'])
