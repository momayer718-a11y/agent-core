"""Confirmatory sample opportunity for an exploratory spatial relation. No intent inference."""
import ast
from collections import Counter,defaultdict
from itertools import product
import json
from pathlib import Path
import sys

from . import observe
from .panel import Grid,parse,require

CANDIDATE='abs(x-u)+a<=p/2'
REF=ast.dump(parse(CANDIDATE),include_attributes=False)
AXES=set(('x','u','a','p'))
COORDS=list(product((-11,-6,-3,0,3,6,11),(-6,-2,0,4),(1,2,3,5),(2,6,10,14,18)))
GRID={'span':len(COORDS),'count':1,'columns':{k:[t[i] for t in COORDS] for i,k in enumerate(('x','u','a','p'))}}
EXPECTED=[int(abs(x-u)+a<=p/2) for x,u,a,p in COORDS]


def equivalent(expr):
    strict=False
    functional=False
    for node in ast.walk(parse(expr)):
        if not isinstance(node,ast.expr):
            continue
        names={s.id for s in ast.walk(node) if isinstance(s,ast.Name)}
        if not AXES<=names or names & set('y z b c v w q g t'.split()):
            continue
        if ast.dump(node,include_attributes=False)==REF:
            strict=True
        try:
            actual=Grid(GRID,{}).ev(node)
        except (ValueError,ArithmeticError,AttributeError,RecursionError):
            continue
        functional|=actual==EXPECTED
    require(not strict or functional,'syntax implies equivalence')
    return strict,functional


def match(action):
    if not action['expr'] or action['pending']:
        return False,False
    parts={action['expr']}
    for *_,k in action['ref']:
        parts.add(action['entry'][k][1])
    a,b=zip(*(equivalent(p) for p in parts),strict=True)
    return any(a),any(b)


def measure(data):
    groups=defaultdict(Counter)
    hits=[]
    for (i,t,g),v in data['visits'].items():
        if v['kind']!='G':
            continue
        found=[]
        for a in v['details']:
            strict,functional=match(a)
            if functional:
                found.append((a,strict))
        record=dict(n=1,syntax=int(any(s for a,s in found)),matched=int(bool(found)),
                    submitted=int(any(a['action']=='end' for a,s in found)),
                    prior=int(any(a['previous'] for a,s in found)),
                    count=len(found))
        if found:
            hits.append(dict(room=i+1,tick=t+1,arm=g,model=v['model'],**record))
        if t==0:
            groups['discovery'].update(record)
            continue
        request='request' if v['view']['request'] else 'blank'
        for label in ('prospective',v['group'],request,request+' '+v['model']):
            groups[label].update(record)
    return dict(groups=dict(groups),hits=hits)


def report(base):
    out=measure(observe.gather(base))
    require(out['groups']['prospective']['n']==370,'G opportunities')
    return out


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
