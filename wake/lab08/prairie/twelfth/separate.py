"""Second physical implementation. A rod has a face, a length and a scar.
No imports from the original simulations.
"""
from csv import DictReader
from fractions import Fraction as F
from functools import cache
from pathlib import Path

BAR = (0,0,0)
BASE = (BAR,BAR,0,0)
MOUNTS = ((1,1),(1,-1),(-1,1),(-1,-1))


def read(name):
    with Path(name+'.csv').open(encoding='utf8') as stream:
        yield from DictReader(stream)


def cells(name,n):
    d = {}
    for rec in read(name):
        values = list(rec.values())
        k = tuple(map(int,values[:n]))
        assert k not in d
        d[k] = tuple(map(F,values[n:]))
    return d


def stringify(seq):
    return ' '.join(map(str,seq))


def number(rod):
    return rod[0]*rod[1]


def held(z):
    return z[2] if z[z[2]][1] else -1


def role(z,m):
    return 'none' if held(z)<0 else 'shaft' if held(z)==m else 'street'


def project(z):
    return number(z[0]),number(z[1]),z[2],z[3]


@cache
def tap(rod,force,c,rule):
    face,n,bruise = rod
    if not force:
        return rod
    if n and face!=force:
        if rule and n==c and not bruise:
            bruise = face
        return face if n>1 else 0,n-1,bruise
    end = c
    if bruise:
        if rule==1 and force!=bruise:
            end -= 1
        if rule==2 and force==bruise:
            end -= 1
    assert n<=end
    return force,n+int(n<end),bruise


@cache
def advance(z,cam,arrivals,c,k,rule=0):
    # Open the morning plate at one of two ticks. Both slots have the
    # same position, regardless of whether a parcel falls on the first.
    a,b,plate,mass = z
    rods = [a,b]
    caught = 0
    for tick in (1,-1):
        for i in range(2):
            if arrivals[i]!=tick:
                continue
            if i==plate and z[i][0]*cam==tick:
                assert not caught
                caught = i+1
            else:
                mass += 1
            rods[i] = tap(z[i],1 if cam==tick else -1,c,rule)
    if rods[1-plate][1]>rods[plate][1]:
        plate = 1-plate
    return (*rods,plate,min(mass,k)),caught


def pulse(j,source,own,other=1,mount=(1,1)):
    raw = (own,other) if source==0 else (other,own)
    return (mount[0]*raw[0] if j in (1,3) else 0,
            mount[1]*raw[1] if j in (2,3) else 0)


def clear():
    tap.cache_clear()
    advance.cache_clear()
