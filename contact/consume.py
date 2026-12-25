"""Exact dynamics of one-use tools. No live models, no assigned agents or persistent holders."""
from collections import Counter
from contextlib import closing
from fractions import Fraction
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

from . import host, port, world
from .counterfactual import WORDS
from .loops import bits
from .trace import FULL


def cards(h,d,i,rename):
    tools=[d[g,i,j]['tool'] for g in 'AD' for j in world.PLATES]
    lamps=world.table(h,i)
    layouts=[world.order(i,'B'),world.order(i,'C')]
    layouts.extend(world.rng(i,'shed',n).sample(world.SITES,16) for n in range(2,8))
    sheets=[]
    for idx in range(8):
        order=layouts[idx if rename else 0]
        view=[lamps[q] for q in order]
        sheet=tuple(bits(order[n-1] for n in port.machine(tool,view) or []) for tool in tools)
        sheets.append(sheet)
    return tuple(sheets)


@lru_cache(maxsize=256)
def indexes(mask):
    return tuple(i for i in range(mask.bit_length()) if mask&(1<<i))


def choices(markings,word):
    return sum(1<<j for j,v in enumerate(markings) if (v&word).bit_count()>=world.THRESHOLD)


def reactions(word,truth,sense):
    if not word:
        yield 0,0,Fraction(1)
        return
    hits=(word&truth).bit_count()
    payoff=6*hits-24
    if not sense:
        yield word,payoff,Fraction(1)
        return
    if hits:
        yield word,payoff-1,Fraction(hits,8)
    if hits<8:
        yield FULL^word,-payoff-1,Fraction(8-hits,8)


def process(gates,truth,starts,scramble=False,sense=False,outputs=None,random_reference=True,
            follow_rule='normal'):
    """Outcome vector contains P(length>=k), payoff and ever-restored probabilities."""
    n=len(gates)
    ids=(1<<n)-1
    if outputs is None:
        outputs=gates
    port.valid(0<n<=8 and len(outputs)==n,'size')
    port.valid(follow_rule in ('normal','exact','near'),'unknown contact rule')
    port.valid(all(len(row)==n and all(v.bit_count() in (0,8) for v in row)
                   for row in (*gates,*outputs)),'bank')
    seeds=tuple(starts.values())
    dim=n+1+len(seeds)
    zeros=(Fraction(),)*dim
    @lru_cache(None)
    def contacts(step,word):
        if step>=n:
            return 0
        normal=choices(gates[step],word)
        if not step or follow_rule=='normal':
            return normal
        equal=sum(1<<j for j in indexes(normal) if gates[step][j]==word)
        return equal if follow_rule=='exact' else normal^equal

    @lru_cache(None)
    def visit(left,right,eligible):
        if not eligible:
            return zeros
        step=n-left.bit_count()
        port.valid(right.bit_count()==n-step and not eligible&~left,'resource mismatch')
        mass=Fraction()
        sums=[Fraction()]*dim
        for g in indexes(eligible):
            take=right if scramble else 1<<g
            for j in indexes(take):
                a=left^(1<<g)
                b=right^(1<<j)
                factor=Fraction(1,eligible.bit_count()*take.bit_count())
                for w,net,p in reactions(outputs[step][j],truth,sense):
                    weight=factor*p
                    future=visit(a,b,a&contacts(step+1,w))
                    mass+=weight
                    sums[0]+=weight
                    for k in range(1,n):
                        sums[k]+=weight*future[k-1]
                    sums[n]+=weight*(net+future[n])
                    for z,original in enumerate(seeds,n+1):
                        restored=step>0 and original!=0 and w==original
                        sums[z]+=weight*(1 if restored else future[z])
        port.valid(mass==1 and sum(sums[:n])<=n-step,'probability or duration')
        return tuple(sums)

    results={}
    def decode(vec):
        tails=tuple(vec[:n])
        port.valid(all(0<=v<=1 for v in tails) and tuple(sorted(tails,reverse=True))==tails,'tail')
        return dict(**{'at_least_'+str(k+1):p for k,p in enumerate(tails)},
                    uses=sum(tails),score=vec[n])
    for k,(name,x) in enumerate(starts.items()):
        v=visit(ids,ids,contacts(0,x))
        entry=decode(v)
        entry['regenerated']=v[n+1+k]
        port.valid(entry['regenerated']<=(v[1] if n>1 else 0),'reproduced too early')
        results[name]=entry
    if random_reference:
        law=Counter(choices(gates[0],word) for word in WORDS)
        port.valid(sum(k.bit_count()*m for k,m in law.items())==849*sum(bool(k) for k in gates[0]),
                   'first pulse marginal')
        mean=[Fraction() for _ in range(dim)]
        for mask,count in law.items():
            values=visit(ids,ids,mask)
            for index,v in enumerate(values):
                mean[index]+=v*count/len(WORDS)
        results['random']=decode(mean)
    visit.cache_clear()
    contacts.cache_clear()
    return results


def study(h,d):
    totals={}
    per_isle=[]
    for i in world.ISLES:
        record={}
        seeds={key:bits(h[i][key]) for key in ('T','F','M','good','other')}
        seeds['absent']=0
        truth=seeds['good']
        for rename in (True,False):
            layers=cards(h,d,i,rename)
            entry={}
            for shuffled,probe in product((False,True),repeat=2):
                label='-'.join(['rename' if rename else 'static',
                                'mixed' if shuffled else 'coupled','sensed' if probe else 'passive'])
                one=process(layers,truth,seeds,shuffled,probe)
                for source,values in one.items():
                    entry.setdefault(source,values['at_least_1'])
                    port.valid(entry[source]==values['at_least_1'],'different initial exposure')
                port.valid(one['absent']['uses']==0,'spontaneous signal')
                record[label]=one
                total=totals.setdefault(label,{})
                for name,scores in one.items():
                    total.setdefault(name,Counter()).update(scores)
        per_isle.append(record)
    def numeric(value):
        if isinstance(value,dict):
            return {k:numeric(v) for k,v in value.items()}
        if isinstance(value,list):
            return [numeric(v) for v in value]
        return float(value)
    return dict(totals=numeric(totals),islands=numeric(per_isle))


def first_group(base):
    h=host.frozen(base)
    with closing(host.connect(base)) as db:
        d={(g,i,j):json.loads(a) for g,i,j,a in db.execute(
           'SELECT role,isle,plate,receipt FROM seats WHERE stage=0')}
    port.valid(len(d)==128,'complete first group required')
    return h,d


def report(base):
    return study(*first_group(base))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
