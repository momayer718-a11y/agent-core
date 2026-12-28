"""Read-only cross-check using string states and DFS."""
import json
from itertools import product
from pathlib import Path


def check(n, rule, row, path=None, width=1):
    table = f'{rule:08b}'[::-1]
    adj = {}
    bad = active = 0
    for bits in product('01', repeat=n):
        s = ''.join(bits)
        pad = s[-1]+s+s[0]
        valid = '11' not in pad and '000' not in pad
        moves = [i for i in range(n) if table[int(pad[i:i+3], 2)] != s[i]]
        bad += not valid and not moves
        active += valid and bool(moves)
        adj[s] = [s[:i]+str(1-int(s[i]))+s[i+1:] for i in moves]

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


if __name__ == '__main__':
    first()
