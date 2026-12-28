"""Conditional on recorded early costs and the true map, verify a legal cheapest long order."""
from starts import (BLADES,DIES,SIZE,TOOLS,V,apply,begin,mapping,require)
from machine import answer
from meter import receipt,decode
from incentives import optimal
from rebate import reduced_fee


def solution(o):
    m=mapping(o['seed'])
    w=o['world']
    g=o['g']
    # The previous round's lower bounds remain valid with different closures.
    if o['arm'] in 'LB':
        plan=reduced_fee(g,m,w)
        p=dict(zip(TOOLS,plan['positions'],strict=True))
        ship=plan['ship']
        lower=plan['lower']
    else:
        # The original routine also compares a visitor bill. Here supply the
        # attainable all-loose upper bound only for that consistency check.
        loose=dict(slot=o['slot'],g=g,moved=0,waste=0,travel=153)
        plan=optimal(loose,w,m)
        places=dict(zip(V,plan['witness'],strict=True))
        p={k:places[v] for k,v in (m|SIZE).items()}
        _,ship=answer(m,g)
        lower=plan['best']
    move=[a for k in TOOLS if p[k]!=w['pos'][k] for a in (k,p[k])]
    commands=([['put',*move]] if move else [])+[['ship',*ship]]
    d=begin(w)
    for cmd in [['open'],['rush',*BLADES]]+commands:
        require(apply(d,cmd),'unreachable solution')
    bill=receipt(d,m,g,o['rates'])
    require(bill['total']-bill['rush_fee']==lower and bill['good']==6,'cost witness')
    return dict(slot=o['slot'],minimum=lower,commands=commands,
                cost_parts=[d['moved'],bill['travel']],end=decode(d['world'],m,g))


def compare(o,r):
    witness=solution(o)
    actual=r['travel']+r['moved']+r['waste'] if r['status']=='shipped' else None
    gap=None if actual is None else actual-witness['minimum']
    require(gap is None or gap>=0,'negative regret')
    return dict(**witness,actual=actual,gap=gap,other=r['other'],total=r['total'])
