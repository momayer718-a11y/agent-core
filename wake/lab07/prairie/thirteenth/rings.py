"""Fresh rings. The contact function has no access to the readout."""
from csv import DictReader
from fractions import Fraction
from functools import cache
from itertools import permutations, product
from math import gcd
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = '01234567'
MARKS = D+'.'
C = ((2,0),(0,1),(0,0),(0,-1),(-2,0),(0,-1),(0,0),(0,1))
TRIPLES = tuple(''.join(v) for v in product(MARKS,repeat=3))


def read(name):
    with (HERE/(name+'.tsv')).open() as f:
        yield from DictReader(f,delimiter='\t')


def table(keys,entries):
    header = keys.split()
    out = ['\t'.join(header)]
    for line in entries:
        assert len(line)==len(header)
        out.append('\t'.join(str(s) for s in line))
    return '\n'.join(out)+'\n'


def weights():
    return sorted(((a,b) for a in range(9) for b in range(9) if gcd(a,b)==1),
                  key=lambda z:Fraction(*z) if z[1] else 9)


def sign(x,y):
    # Sign of x + y times the square root of two.
    if not x or (x>0)==(y>=0):
        u = x or y
    else:
        u = x if x*x>2*y*y else y
    return (u>0)-(u<0)


def transfer(trio,a,b):
    votes = [(int(k),mass) for k,mass in zip(trio,(b,a,b)) if k!='.' and mass]
    best = None
    for angle in range(8):
        x=y=0
        for k,t in votes:
            u,v = C[(k-angle)%8]
            x += u*t
            y += v*t
        diff = 1 if best is None else sign(x-best[0],y-best[1])
        if diff>0:
            best,choice = (x,y),str(angle)
        elif diff==0:
            choice = '.'
    return choice


def transform(h,offset=0,direction=1):
    return ''.join('.' if c=='.' else D[(direction*int(c)+offset)%8] for c in h)


def roll(h,i):
    return h[i:]+h[:i]


def norm(h):
    return transform(h,-int(h[0]))


def family(h):
    out = []
    for q in (h,h[::-1]):
        for i in range(8):
            w=norm(roll(q,i))
            out.extend((w,transform(w,0,-1)))
    return min(out)


def lookup(a,b):
    # Only simultaneous rotations are removed in constructing the table.
    d = {}
    for t in TRIPLES:
        s = next((int(k) for k in t if k!='.'),0)
        key = transform(t,-s)
        if key not in d:
            d[key] = transfer(key,a,b)
        d[t] = transform(d[key],s)
    for t in TRIPLES:
        assert d[t]==d[t[::-1]]
        for q,s in ((1,1),(0,-1)):
            assert d[transform(t,q,s)]==transform(d[t],q,s)
    return ''.join(d[t] for t in TRIPLES)


def rules():
    group = {}
    for a,b in weights():
        code = lookup(a,b)
        group.setdefault(code,[]).append((a,b))
    assert sum(map(len,group.values()))==45
    return group


class Press:
    def __init__(self,code):
        assert len(code)==729
        self.law = dict(zip(TRIPLES,code))
        self.store = {}

    def step(self,h):
        if h not in self.store:
            k=h[-1]+h+h[0]
            self.store[h]=''.join(self.law[k[i:i+3]] for i in range(8))
        return self.store[h]

    def path(self,h,limit=4096):
        seen = {}
        while h not in seen and len(seen)<limit:
            seen[h]=len(seen)
            h=self.step(h)
        return list(seen),seen.get(h),h


def turns(h):
    if '.' in h:
        return None
    return tuple((int(y)-int(x)+4)%8-4 for x,y in zip(h,roll(h,1)))


def readout(h):
    # S and T are exact steps in the positive and negative directions.
    r=turns(h)
    if r is None:
        return 'B'
    if -4 in r:
        return 'X'
    if r==(1,)*8:
        return 'S'
    if r==(-1,)*8:
        return 'T'
    assert sum(r)%8==0
    return str(sum(r)//8)


def spin(label):
    return 1 if label in ('S','1') else -1 if label in ('T','-1') else 0


def endtype(cycle):
    labels = [readout(h) for h in cycle]
    if len(cycle)==1 and labels[0] in ('S','T'):
        return labels[0]
    if all(spin(y)==1 for y in labels):
        return '+'
    if all(spin(y)==-1 for y in labels):
        return '-'
    if all(y=='0' for y in labels):
        return 'zero'
    if all(y in ('B','X') for y in labels):
        return 'stop'
    return 'other'


def starts():
    for z in permutations(D[1:]):
        yield '0'+''.join(z)


def group_list():
    return [(int(r['g']),r['code']) for r in read('laws')]


def batches(name,n=1):
    while (HERE/(name+str(n)+'.tsv')).exists():
        yield from read(name+str(n))
        n+=1
    assert n>1
