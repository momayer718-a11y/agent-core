"""Both denominators for the minimum-size distant rescue experiment."""
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb, factorial

from sand import csv_text


RADII = (*range(1, 17), 32, 64, 128)


def sci(a, b):
    with localcontext() as context:
        context.prec = 40
        return format(Decimal(a)/Decimal(b), '.15E')


def integer(n):
    # Short digit groups, also for numbers longer than the usual conversion limit.
    parts = []
    while n >= 10**12:
        n, z = divmod(n, 10**12)
        parts.append(f'{z:012}')
    return ' '.join([str(n), *reversed(parts)])


def at_deadline(m, j):
    # First order must use both tips on the earliest side. By j, both tips
    # on the opposite side must have been named. Exclude no crossing at all.
    all_named = (6**(j-1)-2*3**(j-1)+1)*6**(m-j)
    never_cross = (2**(j-1)-1)*2**(m-j)
    return all_named-never_cross


def counts(r):
    m, n = 4*r, 4*r+2
    per_shape = 0
    order_count = 0
    for j in range(2, m//2+2):
        multiplicity = 2*comb(m-j, m//2-1)*factorial(m//2)**2
        order_count += multiplicity
        per_shape += multiplicity*at_deadline(m, j)
    assert order_count == factorial(m)
    shapes = factorial(m)//4
    return (shapes*per_shape, (comb(n, 2)-1)**(2*m),
            shapes*order_count*6**m, per_shape)


def race(r):
    # Alternative finite-state count. Draw colors of past edges without
    # replacement while independently drawing future jobs. The first
    # side has already been refreshed at time one.
    m = 4*r
    states = {(0, False): 1}
    favorable = 0
    for t in range(2, m//2+2):
        later = {}
        for (seen, bridge), multiplicity in states.items():
            for tips, crossing in ((0, False), (3, False), (1, True), (2, True)):
                times = 2 if crossing else 1
                key = (seen | tips, crossing or bridge)
                weight = multiplicity*times
                if key[0] == 3:
                    suffixes = 6**(m-t)-(0 if key[1] else 2**(m-t))
                    favorable += weight*comb(m-t, m//2-1)*suffixes
                later[key] = later.get(key, 0)+weight
        states = later
    return Fraction(favorable, comb(m-1, m//2)*6**m)


def distances():
    rows = []
    for r in RADII:
        a, all_words, exact_shape, _ = counts(r)
        assert Fraction(a, exact_shape) == race(r)
        rows.append((r, 4*r+2, 4*r, integer(a), integer(all_words), integer(exact_shape),
                     sci(a, all_words), sci(a, exact_shape)))
    return csv_text('r,n,m,success,all_words,arms_and_tips,rate_all,rate_arms', rows)


if __name__ == '__main__':
    print(distances(), end='')
