"""Observer-built policies. No live action or new calls to a model."""
from collections import Counter
from contextlib import closing
from fractions import Fraction
from itertools import combinations, product
import json
from math import comb
from pathlib import Path
import sys

from . import host, metrics, world
from .port import valid

LABELS=('actual','pass','direct','one','three','borrowed')
UNIVERSE=set(range(1,17))


def vote(slot, measured):
    # No knowledge other than a list of local, paid-for observations.
    return 2*sum((q in slot)==sign for q,sign in measured.items())>=len(measured)


def prob(slot,target,n):
    positive=sum(vote(slot,{q:q in target for q in sample}) for sample in combinations(range(1,17),n))
    return Fraction(positive,comb(16,n))


def alternatives(slot,target,measured,actual,paid):
    """Yield (output distribution, cost). Positions are on the current, visible face."""
    none=[(set(),Fraction(1))]
    options={'actual':([(actual,Fraction(1))],paid),'pass':(none,0)}
    if not slot:
        options.update({k:(none,0) for k in LABELS[2:]})
        return options
    valid(len(slot)==len(target)==8 and slot<=UNIVERSE and target<=UNIVERSE,'balanced tools')
    options['direct']=([(slot,Fraction(1))],0)
    for name,n in [('one',1),('three',3)]:
        p=prob(slot,target,n)
        if n==1:
            valid(p==Fraction(len(slot&target),8),'one measurement')
        options[name]=([(slot,p),(UNIVERSE-slot,1-p)],n)
    selected=slot if vote(slot,measured) else UNIVERSE-slot
    options['borrowed']=([(selected,Fraction(1))],len(measured))
    return options


def expected(outcomes,target,fee):
    valid(sum(p for _,p in outcomes)==1,'probability mass')
    return sum(p*(3*(2*len(choice&target)-len(choice))-fee) for choice,p in outcomes)


def relay(island,inputs,decisions):
    """Sum over realizations. Two contacts to one destination only wake it once."""
    layout=world.order(island,'B')
    n=Fraction()
    live=Fraction()
    mass=Fraction()
    for possible in product(*decisions):
        p=Fraction(1)
        dest=set()
        for choice,w in possible:
            p*=w
            dest.update(world.touch({layout[q-1] for q in choice},inputs))
        n+=len(dest)*p
        live+=bool(dest)*p
        mass+=p
    valid(mass==1,'route probability')
    return n,live


def report(base):
    h,d,r=metrics.load_run(base)
    with closing(host.connect(base)) as db:
        sensed={(g,i,j):{int(k):v=='+' for k,v in json.loads(state)['felt'].items()}
                for g,i,j,state in db.execute("SELECT role,isle,plate,state FROM seats WHERE role IN ('B','C')")}
    tally={}
    onward={name:Counter() for name in LABELS}
    for g in 'BC':
        for i in world.ISLES:
            chosen=metrics.activation(h,d,i,g)
            actions={name:[] for name in LABELS}
            for j in world.PLATES:
                key=g,i,j
                real=r[key]
                v,t=world.setup(h,d,key)
                groups=[g+' all',g+(' actual' if j in chosen else ' copy')]
                if g=='C' and j in chosen:
                    groups.append('C reversed' if (i//2)%2 else 'C unchanged')
                slot=set(v['slot'] or [])
                opts=alternatives(slot,set(t),sensed[key],set(real['positions']),real['paid'])
                gains={name:expected(dist,set(t),fee) for name,(dist,fee) in opts.items()}
                valid(gains['actual']==real['score'] and gains['direct']==real['direct'],'policy check')
                for group in groups:
                    counts=tally.setdefault(group,Counter())
                    counts['n']+=1
                    counts['empty']+=int(not slot)
                    for name,score in gains.items():
                        counts[name]+=score
                        counts[name+' fee']+=opts[name][1]
                        counts[name+' beats actual']+=int(score>real['score'])
                        counts[name+' below actual']+=int(score<real['score'])
                if g=='B' and j in chosen:
                    for name in LABELS:
                        actions[name].append(opts[name][0])
            if g=='B':
                for name in LABELS:
                    n,alive=relay(i,world.marks(d,i,'D'),actions[name])
                    onward[name]['devices']+=n
                    onward[name]['islands']+=alive
                    if name=='actual':
                        valid(n==len(metrics.activation(h,d,i,'C')),'actual routing')
    def convert(source):
        return {k:{m:float(v) if isinstance(v,Fraction) and v.denominator>1 else int(v)
                   for m,v in obj.items()} for k,obj in source.items()}
    return dict(scores=convert(tally),continuation=convert(onward))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
