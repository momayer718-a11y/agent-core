"""Direct current via nodal elimination, independent of series reduction."""
from fractions import Fraction as F


def weighted_edges(L, side):
    copies = L*(L+1)-1
    if side == 'A':
        for k in range(copies):
            j = 1+k*L
            yield 0, j, L+1
            for t in range(1, L):
                yield j, j+t, L
    else:
        assert side == 'B'
        for i in range(1, 1+copies*L):
            yield 0, i, copies+1 if i == 1 else 1


def nodal(edges, g):
    # V[0]=1. Edges have positive integer conductance.
    n = len(edges)
    mat = [[F(g if i == j else 0) for j in range(n+1)] for i in range(n)]
    for a, b, c in edges:
        mat[b-1][b-1] += c
        if a == 0:
            mat[b-1][-1] += c
        else:
            mat[a-1][a-1] += c
            mat[a-1][b-1] -= c
            mat[b-1][a-1] -= c
    for i in range(n):
        for k in range(i+1, n):
            if mat[k][i]:
                ratio = mat[k][i]/mat[i][i]
                for j in range(i, n+1):
                    mat[k][j] -= ratio*mat[i][j]
    v = [F(1)]+[F(0)]*n
    for i in reversed(range(n)):
        v[i+1] = (mat[i][-1]-sum(mat[i][j]*v[j+1]
                                  for j in range(i+1, n)))/mat[i][i]
    currents = [c*(v[a]-v[b]) for a, b, c in edges]
    balance = [g*u for u in v]
    for (a, b, _), current in zip(edges, currents):
        balance[a] += current
        balance[b] -= current
    assert all(u > 0 for u in v) and min(currents) > 0 and not any(balance[1:])
    return balance[0], max(currents)


def check_weighted(data):
    import csv
    rows = list(csv.DictReader(data.splitlines()))
    assert [int(row['L']) for row in rows] == list(range(2, 65))
    for row in rows:
        L = int(row['L'])
        assert row['identical'] == '1'
        assert F(row['ratio']) == F(L*L+1, 2*L)
        assert F(row['A1']) > F(row['threshold']) > F(row['B1'])
        assert row['AL'] == row['BL'] and F(row['A2L']) < F(row['B2L'])
        if L <= 4:
            for g, tag in ((1, '1'), (L, 'L'), (2*L, '2L')):
                sums = []
                for side in 'AB':
                    edges = list(weighted_edges(L, side))
                    assert len(edges)+1 == int(row['n'])
                    total, largest = nodal(edges, g)
                    assert largest == F(row[side+tag])
                    sums.append(total)
                assert sums[0] == sums[1]
