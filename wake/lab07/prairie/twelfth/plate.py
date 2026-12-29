"""Identical crossings. Neither the board nor the reader has a target argument."""
from csv import DictReader
from functools import cache
from itertools import permutations
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ABC = '012'
ORDERS = tuple(''.join(p) for p in permutations(ABC))
CELLS = tuple(range(9))
TRACKS = tuple(tuple(range(3*i,3*i+3)) for i in range(3))+tuple(tuple(range(i,9,3)) for i in range(3))
BLANK = (0,)*9
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def read(name):
    with (HERE/(name+'.tsv')).open() as f:
        yield from DictReader(f,delimiter='\t')


def table(header,rows):
    fields = header.split()
    lines = ['\t'.join(fields)]
    for row in rows:
        assert len(row)==len(fields)
        lines.append('\t'.join(map(str,row)))
    return '\n'.join(lines)+'\n'


def compact(h):
    return ''.join(ALPHABET[z] for z in h)


def decode(s):
    return tuple(ALPHABET.index(z) for z in s)


def wear(h,time):
    return tuple(max(0,x-time) for x in h)


def hit(h,track,p,H,law='drop'):
    x = list(h)
    for k in TRACKS[track]:
        x[k] += p
        if x[k]>H:
            x[k] = 0 if law=='drop' else H
    return tuple(x)


def teach(p,H,i,j,law='drop',rows='01',cols='01'):
    x,loss,shed = BLANK,0,0
    for track,wait in zip((int(rows[0]),int(cols[0])+3,int(rows[1]),int(cols[1])+3),(0,i,j,i)):
        y = wear(x,wait)
        loss += sum(x)-sum(y)
        x = hit(y,track,p,H,law)
        shed += sum(y)+3*p-sum(x)
    assert loss+shed+sum(x)==12*p
    return x,loss,shed


def low(a,b,c):
    if a<b and a<c:
        return '0'
    if b<a and b<c:
        return '1'
    if c<a and c<b:
        return '2'
    return '-'


def rows(h):
    a,b,c,d,e,f,g,k,l = h
    return low(a,b,c)+low(d,e,f)+low(g,k,l)


def cols(h):
    a,b,c,d,e,f,g,k,l = h
    return low(a,d,g)+low(b,e,k)+low(c,f,l)


def decide(h,r):
    i = 3*int(r)
    return low(h[i],h[i+1],h[i+2])


def settings():
    for p in range(2,17):
        for H in range(p,3*p+1):
            for i in range(1,5):
                for j in range(1,9):
                    yield p,H,i,j


class Key(NamedTuple):
    p:int
    H:int
    i:int
    j:int
    w:int

    def ready(self):
        return wear(teach(self.p,self.H,self.i,self.j)[0],self.w)

    def stamp(self,h,r,c):
        y = hit(h,int(r),self.p,self.H)
        z = hit(wear(y,self.i),3+int(c),self.p,self.H)
        return wear(z,self.j)


def seeds():
    for line in read('initial'):
        if line['law']=='drop':
            spec = [int(line[k]) for k in ('p','H','i','j')]
            for w,x in enumerate(line['rows'].split(',')):
                if x==ABC:
                    yield Key(*spec,w)
