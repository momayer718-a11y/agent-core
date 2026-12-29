"""Arrival histories with unknown whole-period transit offsets."""
from functools import lru_cache
from itertools import product
import json
import ring


def delayed(m,p,i,extra,limit):
    # A common five ticks have been suppressed. Before the intervention
    # departures have always occurred at all multiples of p, including t<0.
    delay = extra*p
    x = m.words[i]
    w = sum(1<<t for t in range(0,delay,p))
    w |= (x & ((1<<m.start)-1))<<delay
    for t in range(m.start+delay,limit,m.period):
        w |= (x>>m.start)<<t
    return w&((1<<limit)-1)


def tables(m,p,options=(0,1,2)):
    n = len(m.words)
    cut = m.start + max(options)*p
    length = cut+m.period
    a = [delayed(m,p,i,0,length) for i in range(n)]
    b = {(i,k):delayed(m,p,i,k,length) for i in range(n) for k in options}
    aliases = {}
    for (i,k),x in b.items():
        aliases[x] = aliases.get(x,0) | 1<<i
    possible = {}
    links = {}
    for key,x in b.items():
        possible[key] = aliases[x]
        # Which deflectors remain at an outlet with this stream?
        cost = [(x^y).bit_count() if (x^y)>>cut==0 else None for y in a]
        links[key] = tuple(sum(1<<j for j,r in enumerate(cost) if r is not None and r<h)
                           for h in ring.WALL)
    return possible,links


def matcher(n):
    # For ease of evaluating forced matches, columns are listed in order
    # of their actual origins. Candidate masks alone constrain feasible maps.
    @lru_cache(maxsize=150000)
    def ways(tail,available):
        if not tail:
            return 1,0
        col = n-len(tail)
        choices = tail[0] & available
        count,forced = 0,(1<<n)-1
        while choices:
            bit = choices & -choices
            choices -= bit
            number,common = ways(tail[1:],available-bit)
            if number:
                count += number
                forced &= common | (bit & (1<<col))
        return count,forced if count else 0
    return lambda masks:ways(tuple(masks),(1<<n)-1)


def actual(masks):
    n = len(masks)
    exits = set()
    good = empty = crowded = 0
    for i,bits in enumerate(masks):
        if bits:
            gate = bits & -bits
            exits.add(gate)
            good += gate==1<<i
            crowded += bits!=gate
        else:
            empty += 1
    return (good,n-good-empty,empty,crowded,int(not crowded and len(exits)==n))


def outcome(delays,links):
    per_port = [links[i,k] for i,k in enumerate(delays)]
    return tuple(actual(row) for row in zip(*per_port))


def record(n):
    possible,links = tables(ring.traffic(n,3,0,1),3)
    # The no-conflict motion is the infinite synchronized baseline.
    _,base = tables(ring.traffic(n,3,0,1,'separate'),3)
    if any(b!=(1<<n)-1 for row in base.values() for b in row):
        raise ValueError('prehistory')
    explain = matcher(n)
    index,catalog,values = {},[],[]
    for delays in product(range(3),repeat=n):
        feasible,forced = explain(possible[i,k] for i,k in enumerate(delays))
        if feasible<1:
            raise ValueError('actual mapping excluded')
        score = outcome(delays,links)
        if score not in index:
            index[score] = len(catalog)
            catalog.append(score)
        values.append([feasible,forced,index[score]])
    return dict(n=n,catalog=catalog,values=values)


def survey():
    for n in range(2,11):
        yield record(n)


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')),flush=True)
