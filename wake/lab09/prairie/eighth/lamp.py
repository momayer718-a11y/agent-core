"""Exact word frequencies for the lamp. Lumping uses only rotations and reflection."""
from collections import Counter, deque
from fractions import Fraction
from math import comb, gcd
from mirror import kernel
import csv
import sys


def matrices(n,k,on):
    full = kernel(n,k,on)
    orbit, roots, sizes = {}, [], []
    for x in full:
        if x in orbit:
            continue
        y = int(format(x,'0%db'%n)[::-1],2)
        group = {(z<<a | z>>(n-a))&((1<<n)-1) for a in range(n) for z in (x,y)}
        for v in group:
            orbit[v] = len(roots)
        roots.append(x)
        sizes.append(len(group))
    assert set(full)==set(orbit)
    rows = []
    for x in full:
        changes = Counter()
        for i,y,weight in full[x]:
            if i<0:
                idle = weight
            else:
                changes[orbit[y]] += weight
        row = (idle,tuple(sorted(changes.items())))
        if x==roots[orbit[x]]:
            rows.append(row)
        else:
            assert rows[orbit[x]]==row
    return tuple(sizes),rows


def advance(mass,rows,lit):
    if lit:
        z = [0]*len(mass)
        for m,(_,out) in zip(mass,rows):
            for j,v in out:
                z[j] += m*v
        return tuple(z)
    return tuple(m*row[0] for m,row in zip(mass,rows))


def frequencies(start,rows,depth):
    levels = [[] for _ in range(depth+1)]

    def visit(mass,t):
        levels[t].append(sum(mass))
        if t<depth:
            for light in (0,1):
                visit(advance(mass,rows,light),t+1)
    visit(start,0)
    return levels


def exact_test(left,right):
    # An invariant span test for equality at all lengths on the combined system.
    a,A = left
    b,B = right
    m = len(a)
    basis = {}
    todo = deque([('',a+tuple(-v for v in b))])
    while todo:
        word,v = todo.popleft()
        original = v
        if sum(v):
            return word,len(basis)
        for j in range(len(v)):
            if v[j]:
                if j in basis:
                    u = basis[j]
                    v = tuple(x*u[j]-y*v[j] for x,y in zip(v,u))
                    d = gcd(*v) or 1
                    v = tuple(x//d for x in v)
                else:
                    basis[j] = v
                    for lit in (0,1):
                        # Propagate original, not row-reduced, prefixes.
                        x = advance(original[:m],A,lit)
                        y = advance(original[m:],B,lit)
                        todo.append((word+str(lit),x+y))
                    break
        assert len(basis)<=len(a)+len(b)
    return 'identical',len(basis)


def study():
    report = [['n','k','drive','ticks','distinct_words','accuracy','best_word','excess_mass']]
    checks = [['n','k','drive','orbits_each','first_difference','span_dimension_if_tied']]
    witnesses = [['n','k','ticks','word','mass_k','mass_complement','denominator']]
    for n in range(8,15,2):
        for k in range(2,n//2,2):
            for on in (0,1):
                u,v = matrices(n,k,on),matrices(n,n-k,on)
                assert len(u[0])==len(v[0])
                a,b = frequencies(*u,10),frequencies(*v,10)
                first = None
                for t,(p,q) in enumerate(zip(a,b)):
                    den = comb(n,k)*(16*n)**t
                    assert sum(p)==sum(q)==den
                    diff = [x-y for x,y in zip(p,q)]
                    total = sum(abs(z) for z in diff)
                    asword = lambda j: bin(j)[2:].zfill(t) if t else ''
                    best = asword(diff.index(max(diff))) if total else ''
                    report.append([n,k,on,t,sum(d!=0 for d in diff),
                                   str(Fraction(1,2)+Fraction(total,4*den)),
                                   best,str(Fraction(max(diff),den))])
                    if total and first is None:
                        first = t
                        witnesses.extend([n,k,t,asword(i),p[i],q[i],den]
                                         for i,z in enumerate(diff) if z)
                dim = ''
                if first is None:
                    first,dim = exact_test(u,v)
                checks.append([n,k,on,len(u[0]),first,dim])
    return report,checks,witnesses


if __name__=='__main__':
    result = study()
    csv.writer(sys.stdout,lineterminator='\n').writerows(result[int(sys.argv[1])])
