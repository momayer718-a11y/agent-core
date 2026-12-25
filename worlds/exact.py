"""Exact first-bite predictions for fixed founders, without sampling."""
from collections import Counter
from fractions import Fraction
from math import comb


def enumerate_maps(budget=20, early_stop=True):
    """Group balanced maps by the visited prefix, counting all possible suffixes."""
    groups = Counter()

    def visit(a, b, left, extra):
        if left <= int(early_stop) or a+b == 24:
            groups[b,extra] += comb(24-a-b,12-a)
            return
        if a < 12:
            # With a single bite left, even a match may make a single gap.
            visit(a+1,b,max(0,left-4),int(left==1))
        if b < 12:
            visit(a,b+1,left-1,extra)
    visit(0,0,budget,0)
    return groups


def estimate(counts):
    present = sum(v for (b,a),v in counts.items() if b+a)
    hit = sum(v*Fraction(b,b+a) for (b,a),v in counts.items() if b+a)
    return present,counts.total(),float(hit/present)


if __name__ == '__main__':
    standard = enumerate_maps()
    spend = enumerate_maps(early_stop=False)
    short = sum((enumerate_maps(i,False) for i in range(1,21)), Counter())
    for name,counts in [('stop before last blind bite',standard),('spend all',spend),
                        ('forced death uniformly at 1 to 20 bites',short)]:
        print(name, 'maps with single, total, hit if selecting a uniform single',estimate(counts))
