"""Minimum number of missing directions using rigid oriented tree types."""
from itertools import count
from math import comb

from panel import row


def rooted(size,earlier):
    # Coefficient of x^(size-1) in the product over allowable branch types.
    coeff = [1]+[0]*(size-1)
    for i,r in enumerate(earlier[1:],1):
        choices = 2*r
        ways = [comb(choices,j) for j in range(min(choices,(size-1)//i)+1)]
        updated = [0]*size
        for j,c in enumerate(ways):
            for k in range(size-j*i):
                updated[k+j*i] += c*coeff[k]
        coeff = updated
    return coeff[-1]


def catalogue(limit):
    numbers = [0]
    used = 0
    for size in count(1):
        marked = rooted(size,numbers)
        numbers.append(marked)
        by_edge = sum(numbers[a]*numbers[size-a] for a in range(1,size))
        types = marked-by_edge
        used += size*types
        yield size,marked,by_edge,types,used
        if used>limit:
            break


def experiment(limit=4096):
    trees = ['size,rooted,edge_marked,unrooted,total_vertices']
    optimal = ['n,components,min_removed,max_kept,last_size,used_at_last,extra']
    catalogue_rows = list(catalogue(limit))
    trees.extend(row(*v) for v in catalogue_rows)
    for n in range(3,limit+1):
        spare = n
        parts = 0
        for size,_,_,kinds,_ in catalogue_rows:
            used = min(kinds,spare//size)
            if used:
                last,qty = size,used
            parts += used
            spare -= size*used
        removed = n-parts
        optimal.append(row(n,parts,removed,n*(n-1)-removed,last,qty,spare))
    return {'trees':trees,'optimal':optimal}


if __name__=='__main__':
    print(*experiment()['trees'],sep='\n')
