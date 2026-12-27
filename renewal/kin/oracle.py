"""Exact observer only. No gate imports this module or its outputs."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, permutations
import json
import sys

from . import world as w, graphs as g
from .surface import require, dump

BITS = {e:1<<k for k,e in enumerate(g.P)}
PATH = w.HERE/'space.json'
DIGITS = '01234567'


def pack(graph):
    return sum(BITS[g.sort2(i,j)] for i,j in graph)


def unpack(mask):
    return tuple(e for e,bit in BITS.items() if mask & bit)


def tag(graph):
    return '.'.join(g.display(g.canonical(graph),DIGITS)) or '-'


def shape(code):
    return g.parse(code.split('.'),DIGITS) if code!='-' else ()


def reach(direct):
    """Length 1 or 2, inclusive. Count direct links twice in total payment."""
    links = unpack(direct)
    adj = [set() for _ in g.N]
    for i,j in links:
        adj[i].add(j)
        adj[j].add(i)
    return direct | sum(BITS[i,j] for i,j in g.P if adj[i]&adj[j])


def points(direct,covered,requests):
    return (direct&requests).bit_count()+(covered&requests).bit_count()


def score(graph,requests):
    mask = pack(graph)
    return points(mask,reach(mask),pack(requests))


def all_networks():
    """All labelled, feasible placements without connectivity assumptions."""
    counts = [0]*8
    def extend(first, left, value):
        if left==0:
            yield value
            return
        for k in range(first,29-left):
            i,j = g.P[k]
            if counts[i]==3 or counts[j]==3:
                continue
            counts[i]+=1
            counts[j]+=1
            yield from extend(k+1,left-1,value | (1<<k))
            counts[i]-=1
            counts[j]-=1
    yield from extend(0,7,0)


def orbit(graph):
    return {sum(BITS[(a,b) if a<b else (b,a)] for i,j in graph
                for a,b in [(order[i],order[j])]) for order in permutations(g.N)}


def histogram(variants,jobs):
    counts = Counter()
    codes = {}
    for d,near in variants:
        score = points(d,near,jobs)
        counts[score]+=1
        codes.setdefault(score,d)
    return {str(s):[counts[s],codes[s]] for s in sorted(counts)}


def build():
    jobs = sorted({pack(w.exposure(b,r)[k]) for b,r in w.PAIRS for k in ('old','broad')})
    result = {str(m):{} for m in jobs}
    census = {}
    remaining = set(all_networks())
    total = len(remaining)
    sample = sorted(remaining)
    for mask in sample:
        if mask not in remaining:
            continue
        key = tag(unpack(mask))
        variants = orbit(shape(key))
        require(variants<=remaining and mask in variants and key not in census
                and 40320%len(variants)==0,'inconsistent orbit')
        remaining.difference_update(variants)
        census[key] = len(variants)
        realized = [(q,reach(q)) for q in sorted(variants)]
        for j in jobs:
            result[str(j)][key] = histogram(realized,j)
    require(not remaining and sum(census.values())==total,'incomplete enumeration')
    return dict(total=total,classes=census,requests=result)


@lru_cache(None)
def space():
    return json.loads(PATH.read_text())


def column(graph):
    return space()['requests'][str(pack(graph))]


def ceiling(col,key):
    return max(map(int,col[key])) if key!='-' else 0


def details(b,r,a):
    p = w.exposure(b,r)
    src,alt = (p[k] for k in (('old','broad') if a=='A' else ('broad','old')))
    here,other = column(src),column(alt)
    return here,other


def spectrum(b,r,a,points):
    """Count labelled same-score choices and how many favour either market after erasure."""
    here,other = details(b,r,a)
    counts = {'+':0,'=':0,'-':0}
    variants,exemplars = [],{}
    for tag,cells in here.items():
        if str(points) not in cells:
            continue
        variants.append(tag)
        n,mask = cells[str(points)]
        diff = ceiling(here,tag)-ceiling(other,tag)
        sign = '+' if diff>0 else '-' if diff<0 else '='
        counts[sign]+=n
        exemplars.setdefault(sign,mask)
    return dict(counts=counts,types=variants,examples=exemplars)


def check(data):
    classes = data['classes']
    require(sum(classes.values())==data['total'],'wrong number of legal choices')
    for job,col in data['requests'].items():
        require(set(col)==set(classes),'missing class')
        for kind,values in col.items():
            require(sum(n for n,q in values.values())==classes[kind],'missing placements')
            for val,(n,mask) in values.items():
                require(n>0 and tag(unpack(mask))==kind and score(unpack(mask),unpack(int(job)))==int(val),
                        'wrong witness')
    return data['total'],len(classes),len(data['requests'])


if __name__=='__main__':
    data = build()
    print('networks, shapes, distinct demand matrices',*check(data))
    if '--write' in sys.argv:
        with PATH.open('x') as f:
            f.write(dump(data)+'\n')
    else:
        require(data==space(),'different score spectrum')
