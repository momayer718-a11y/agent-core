"""Read-only cross-check using string states and DFS."""
import json
from itertools import product, combinations
from pathlib import Path


def check(n, rule, row, path=None, width=1):
    tables = [f'{rule:08b}'[::-1]]*n if type(rule) is int else [
        f'{dict(A=5,B=13,C=69)[k]:08b}'[::-1] for k in rule]
    adj = {}
    bad = active = 0
    for bits in product('01', repeat=n):
        s = ''.join(bits)
        pad = s[-1]+s+s[0]
        valid = '11' not in pad and '000' not in pad
        moves = [i for i in range(n) if tables[i][int(pad[i:i+3], 2)] != s[i]]
        bad += not valid and not moves
        active += valid and bool(moves)
        adj[s] = []
        for k in range(1,min(width,len(moves))+1):
            for group in combinations(moves,k):
                out = list(bits)
                for j in group:
                    out[j] = '01'[bits[j]=='0']
                adj[s].append(''.join(out))

    depth = {}

    def visit(s):
        if s in depth:
            if depth[s] is None:
                raise Cycle
            return depth[s]
        depth[s] = None
        depth[s] = 1 + max((visit(y) for y in adj[s]), default=-1)
        return depth[s]

    try:
        longest = max(map(visit, adj))
    except Cycle:
        longest = -1
    assert row == [sum(map(len, adj.values())), bad, active, longest], (rule,n,row)
    if path is not None:
        trace = [f'{x:0{n}b}'[::-1] for x in path]
        assert len(trace) == longest+1 and trace[-1] in adj
        assert all(y in adj[x] for x,y in zip(trace, trace[1:]))


class Cycle(Exception):
    pass


def first():
    data = list(map(json.loads, Path('first.jsonl').read_text().splitlines()))
    assert [d['rule'] for d in data] == list(range(256))
    winners = []
    for d in data:
        rows = d['rows']
        assert len(rows) == 7
        if all(b == a == 0 and t >= 0 for _,b,a,t in rows):
            winners.append(d['rule'])
            assert len(d['paths']) == 7
        else:
            assert 'paths' not in d
        for n,row in enumerate(rows,3):
            check(n,d['rule'],row,d.get('paths',[None]*7)[n-3])
    assert winners == [5,13,69]
    print('first OK', winners)


def second():
    data = list(map(json.loads, Path('second.jsonl').read_text().splitlines()))
    expected = [''.join(r) for n in range(3,8) for r in product('ABC', repeat=n)]
    assert [d[0] for d in data] == expected
    for r,pred,a,b in data:
        n = len(r)
        # Left endpoint sees 011, right sees 110.
        rules = [dict(A=5,B=13,C=69)[x] for x in r]
        assert pred == all(((u>>3)&1)+((v>>6)&1)==1
                           for u,v in zip(rules,rules[1:]+rules[:1]))
        check(n,r,a,width=2)
        check(n,r,b,width=n)
        assert pred == (a[3]>=0) == (r in ('B'*n,'C'*n))
        assert b[3] == -1 and a[2] == b[2] == 0
        if pred:
            assert a[1] == 0 and a[3] == 2*n-4
    assert sum(a[1]>0 for _,_,a,_ in data)==1914
    assert [sum(d[i][0] for d in data) for i in (2,3)]==[2251638,4075038]
    print('second OK',len(data),'assemblies x 2')


if __name__ == '__main__':
    first()
    second()
