"""Two wall dynamics. Position i is between wall slots i-1 and i."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
from itertools import combinations
from math import comb, gcd
import csv
import sys


def walls(n):
    return [x for x in range(1,(1<<n)-1) if x.bit_count()%2==0]


def exits(n, rule):
    table = {}
    for x in walls(n):
        choices = {}
        for i in range(n):
            l,r = 1<<((i-1)%n),1<<i
            if (not x&l and x&r) or (rule == 150 and x&l and not x&r):
                choices[i] = x^(l|r)
        table[x] = choices
    return table


def lengths():
    yield ['n','comparison','wall_pairs','max_142','start_a','start_b',
           'common_word','unbounded_pairs_150','other_pairs_150']
    for n in range(5,11):
        one, both = exits(n,142),exits(n,150)

        @cache
        def longest(a,b):
            return max(((i,)+longest(one[a][i],one[b][i])
                        for i in one[a].keys() & one[b].keys()),key=lambda z:(len(z),z),default=())

        count = [0,0]
        repeat = [0,0]
        best = [(-1,),(-1,)]
        for a,b in combinations(walls(n),2):
            w = longest(a,b)
            loop = bool(both[a].keys() & both[b].keys())
            for j in range(1+int(a.bit_count()!=b.bit_count())):
                count[j] += 1
                repeat[j] += loop
                if len(w) > best[j][0]:
                    best[j] = len(w),a,b,w
        for j,label in enumerate(['pattern','count']):
            length,a,b,w = best[j]
            yield [n,label,count[j],length,a,b,' '.join(map(str,w)),repeat[j],count[j]-repeat[j]]
        longest.cache_clear()


def accuracy(n, rule, limit=1000000, stop=32):
    # A vector has integer mass per possible current wall word. Its weight
    # is the sum of common scalar factors across histories giving that ratio.
    choices = exits(n,rule)
    start = tuple((x,comb(n,6-x.bit_count())) for x in choices if x.bit_count() in (2,4))
    scale = sum(v for _,v in start)
    vectors = {start:1}
    overlap = scale//2
    yield 0, Fraction(1,2), len(vectors)
    for t in range(1,stop+1):
        updated = defaultdict(int)
        scale *= 2*n
        overlap = 0
        for state, mult in vectors.items():
            bins = [[] for _ in range(n+1)]
            for x,w in state:
                bins[n].append((x,w*(2*n-len(choices[x]))))
                for i,y in choices[x].items():
                    bins[i].append((y,w))
            for block in bins:
                if not block:
                    continue
                totals = [0,0]
                factor = 0
                for x,v in block:
                    totals[x.bit_count()//2-1] += v
                    factor = gcd(factor,v)
                if not min(totals):
                    continue  # disjoint histories never become ambiguous again
                overlap += mult*min(totals)
                key = tuple(sorted((x,v//factor) for x,v in block))
                updated[key] += mult*factor
                if len(updated)>limit:
                    yield t,'cutoff',len(updated)
                    return
        vectors = updated
        if t in (1,2,4,8,16,32):
            yield t,1-Fraction(overlap,scale),len(vectors)


def ticks():
    yield ['n','rule','ticks','accuracy','ambiguous_vectors']
    for n in (5,6):
        for r in (142,150):
            for t,p,v in accuracy(n,r):
                yield [n,r,t,str(p),v]


if __name__ == '__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows((lengths,ticks)[int(sys.argv[1])]())
