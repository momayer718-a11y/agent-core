"""Two switches in each of the alternating layers, four input lanes."""
from fractions import Fraction

LANES = (0,1,2,3)


def csv(head,rows):
    return head+'\n'+''.join(','.join(map(str,z))+'\n' for z in rows)


def ratio(v):
    a = Fraction(v)
    return f'{a.numerator:_}/{a.denominator:_}'


def show(seq):
    return ' '.join(str(x) for x in seq)


def trace(s,entry,L):
    # Switch 0 in a layer is the pair containing lane 0. Use the other
    # binary digit to select the pair. A cross changes the current digit.
    x = entry
    used = 0
    for z in range(L):
        bit = z%2
        pair = (x>>(1-bit)) & 1
        flag = 1 << (2*z+pair)
        if s & flag:
            x ^= 1 << bit
        used |= flag
    return x,s^used


def yard(L):
    exits = []
    steps = []
    for s in range(4**L):
        out,nxt = zip(*(trace(s,i,L) for i in LANES))
        assert set(out)==set(LANES)
        exits.append(out)
        steps.append(nxt)
    for lane in LANES:
        assert len(set(row[lane] for row in steps))==4**L
    return exits,steps


def transplant(live,silent,direct):
    overlap = (live^silent) & direct
    return live^overlap,silent^overlap
