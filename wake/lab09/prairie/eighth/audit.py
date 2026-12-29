"""Independent checks using word replacement, Tarjan and linear equations."""
import csv
from fractions import Fraction
from itertools import product, combinations
from pathlib import Path
import sys


def read(name):
    with Path(__file__).with_name(name).open() as f:
        return list(csv.reader(f))


def numbered(word):
    return int(word[::-1], 2)


def replacements(word, outputs):
    padded = word[-1]+word+word[0]
    for i, old in enumerate(word):
        inputs = padded[i:i+3]
        if len(outputs) == 4:
            inputs = inputs[::2]
        new = outputs[int(inputs,2)]
        if old != new:
            yield word[:i]+new+word[i+1:]


def terminal(edges):
    indices, low, waiting, onstack, closed = {}, {}, [], set(), []

    def visit(x):
        low[x] = indices[x] = len(indices)
        onstack.add(x)
        waiting.append(x)
        for y in edges[x]:
            if y not in indices:
                visit(y)
                low[x] = min(low[x], low[y])
            elif y in onstack:
                low[x] = min(low[x], indices[y])
        if indices[x] == low[x]:
            group = set()
            while True:
                y = waiting.pop()
                group.add(y)
                onstack.remove(y)
                if y == x:
                    break
            if all(group.issuperset(edges[y]) for y in group):
                closed.append(group)

    for x in edges:
        if x not in indices:
            visit(x)
    return closed


def solve(group, edges):
    # Rotations that preserve this class preserve its unique stationary law.
    n = len(next(iter(group)))
    shifts = [i for i in range(n) if all(x[i:]+x[:i] in group for x in group)]
    label, reps = {}, []
    for x in sorted(group):
        if x not in label:
            for i in shifts:
                label[x[i:]+x[:i]] = len(reps)
            reps.append(x)
    count = len(reps)
    # Rate out of each orbit into each destination, per individual source word.
    a = [[0]*(count+1) for _ in reps]
    for j,x in enumerate(reps):
        for y in edges[x]:
            a[label[y]][j] += 1
            a[j][j] -= 1
    a[-1] = [1]*(count+1)
    a = [list(map(Fraction,row)) for row in a]
    for i in range(count):
        j = next(k for k in range(i,count) if a[k][i])
        a[i], a[j] = a[j], a[i]
        a[i] = [v/a[i][i] for v in a[i]]
        for j in range(count):
            if j != i and a[j][i]:
                a[j] = [s-a[j][i]*v for s,v in zip(a[j],a[i])]
    sizes = [0]*count
    for i in label.values():
        sizes[i] += 1
    p = {x:a[i][-1]/sizes[i] for x,i in label.items()}
    assert sum(p.values()) == 1 and min(p.values()) > 0
    # Validate the lifted solution at every word, including the dropped equation.
    residual = {x:len(edges[x])*p[x] for x in group}
    for x in group:
        for y in edges[x]:
            residual[y] -= p[x]
    assert all(v == 0 for v in residual.values())
    return p


def check_laws(n, r, active, edges, laws, pairs):
    signatures, unbiased = {}, {}
    for g in active:
        key = min(map(numbered,g))
        p = solve(g,edges)
        unbiased[key] = all(sum(p[x] for x in g if x[i]=='1') == Fraction(1,2)
                            for i in range(n))
        lines = []
        for i in range(n):
            d = dict.fromkeys(['00','01','10','11'],0)
            for x,v in p.items():
                d[(x+x)[i:i+2]] += v
            lines.append(':'.join(map(str,d.values())))
        signatures[key] = ' '.join(lines)
        laws.append(list(map(str,[n,r,key,len(g),int(len(set(p.values()))==1),
                                  int(unbiased[key]),signatures[key]])))
    for x,y in combinations(sorted(signatures),2):
        result = 'fail'
        if unbiased[x] and unbiased[y]:
            result = 'strong' if signatures[x] == signatures[y] else 'weak'
        status = result if all(len(g)<=256 for g in active) else 'pending'
        pairs.append(list(map(str,[n,r,x,y,status,result])))


def audit():
    sys.setrecursionlimit(max(4096,sys.getrecursionlimit()))
    laws, pairs = [], []
    for bits,filename in ((4,'first.csv'),(8,'second.csv')):
        table = read(filename)
        pos = 0
        for n in range(3,11):
            words = list(map(''.join,product('01',repeat=n)))
            for r in range(1<<bits):
                outputs = bin(r)[2:].zfill(bits)[::-1]
                edges = {x:list(replacements(x,outputs)) for x in words}
                f = p = 0
                active = []
                for g in terminal(edges):
                    if len(g) == 1:
                        f += 1
                    elif any(len(set(col))==1 for col in zip(*g)):
                        p += 1
                    else:
                        active.append(g)
                pos += 1
                assert table[pos] == [str(n),str(r),str(f),str(p),
                                      ' '.join(map(str,sorted(map(len,active))))], (filename,n,r)
                if len(active)>1:
                    assert bits == 8
                    check_laws(n,r,active,edges,laws,pairs)
        assert pos == len(table)-1
    assert sorted(laws) == sorted(read('profiles.csv')[1:])
    assert sorted(pairs) == sorted(read('pairs.csv')[1:])
    print('Tarjan and rational orbit equations: 128 + 2048 rows,',
          len(laws),'classes,',len(pairs),'pairs')


if __name__ == '__main__':
    audit()
