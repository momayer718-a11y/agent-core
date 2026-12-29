"""Two working positions per source, one actual passage of a transverse load."""
from itertools import permutations
from math import prod
import json
import receipt
import ring


def orders(n):
    if n<=7:
        yield from permutations(range(n))
    else:
        yield tuple(range(n))
        yield tuple(reversed(range(n)))


def supply(n):
    m = ring.traffic(2*n,3,0,1)
    if m is None:
        raise RuntimeError('unresolved motion')
    cut = m.start+6
    if min(ring.counts(m))==0:
        raise ArithmeticError('inactive site')
    streams = [[receipt.delayed(m,3,i,r,cut+m.period) for r in range(3)]
               for i in range(2*n)]
    return cut,streams


def ports(cut,streams,order):
    # Encode a wheel advancing by 0, 1 or 2 teeth as two threshold planes.
    # Hamming distance across the two planes is absolute relative motion.
    n = len(order)
    pair = list(range(n))+list(order)
    channels = []
    for i in range(n):
        other = pair.index(i,n)
        for x,y in zip(streams[i],streams[other]):
            channels.append((x|y,x&y))
    groups = {}
    for index,(low,high) in enumerate(channels):
        groups.setdefault((low>>cut,high>>cut),[]).append((index,low,high))
    for low,high in channels:
        direct = [0]*len(ring.WALL)
        bank = [0]*len(ring.WALL)
        exact = tail = 0
        for k,x,y in groups[low>>cut,high>>cut]:
            i,r = divmod(k,3)
            loss = (low^x).bit_count()+(high^y).bit_count()
            tail |= 1<<i
            if loss==0:
                exact |= 1<<i
            for j,h in enumerate(ring.WALL):
                if loss<h:
                    bank[j] |= 1<<i
                    if r==0:
                        direct[j] |= 1<<i
        yield (exact,tail,*direct,*bank)


def validity(n,results):
    # Multiply the number of admissible transit times per physical outlet.
    # Neither friction nor chute priority couples different outlets.
    return [prod(sum(results[3*i+r][k]==1<<i for r in range(3))
                 for i in range(n)) for k in range(2,2+2*len(ring.WALL))]


def survey():
    for n in range(2,37):
        cut,streams = supply(n)
        codes,catalog,layouts = {},[],[]
        for order in orders(n):
            results = list(ports(cut,streams,order))
            for entry in results:
                if entry not in codes:
                    codes[entry] = len(catalog)
                    catalog.append(entry)
            layouts.append([[codes[entry] for entry in results],validity(n,results)])
        yield dict(n=n,catalog=catalog,layouts=layouts)


if __name__=='__main__':
    for r in survey():
        print(json.dumps(r,separators=(',',':')),flush=True)
