"""Compile single-neighbour steps to local tables, then explore mixed-radix states."""
from collections import deque
from hashlib import sha256
from itertools import product
import json
from math import prod
from struct import pack_into

from bench import topology


def contact(i, policy, left, me, right):
    if me == '1':
        return '-' if left in '1-' else None
    if me == '-':
        return '0'
    if i >= 2:
        if me == '0':
            return 'a' if left not in '1-' else None
        if me == 'a':
            return 'u' if right not in '1-' else None
        return '1'

    outer, peer = (left, right) if i == 0 else (right, left)
    if me == '0':
        return 'a' if outer not in '1-' else None
    if me == 'a':
        allowed = '0au' if policy[0] == 'E' else '0au+yc'
        return 'u' if peer in allowed else None
    if me == '+':
        action = 'G' if peer in '0au' else policy[1 if peer in '+yc' else 2]
        return {'G': 'y', 'C': 'c', 'W': None}[action]
    return {'u': '+', 'y': '1', 'c': '0'}[me]


def legal(word):
    return all((word[i-1] != '1' if c == '1' else '1' in (word[i-1], word[(i+1) % len(word)]))
               for i, c in enumerate(word))


def compile_tables(letters, policies, step):
    tables = []
    n = len(letters)
    for i, alphabet in enumerate(letters):
        table = {}
        for a, b, c in product(letters[i-1], alphabet, letters[(i+1) % n]):
            decision = step(i, policies[i] if i < 2 else None, a, b, c)
            if decision is not None:
                delta = (alphabet.index(decision)-alphabet.index(b))*prod(map(len, letters[:i]))
                flag = (1+alphabet.index(decision)) << (4*i)
                table[a+b+c] = (delta, flag)
        tables.append(table)
    return tables


def explore(letters, tables, dirty, bright='1-'):
    n = len(letters)
    cap = prod(map(len, letters))
    labels = [''.join(reversed(v)) for v in product(*reversed(letters))]
    sources = [s for s, x in enumerate(labels) if set(x) <= {'0', '1'}]
    parent = dict.fromkeys(range(cap) if dirty else sources)
    todo = deque(parent)
    degree, graph = [0]*cap, {}
    signature = bytearray(4*cap)
    bad = edges = 0
    example = None
    while todo:
        s = todo.popleft()
        x = labels[s]
        padded = x[-1]+x+x[0]
        adj = graph[s] = []
        code = 1 << 31
        for i, table in enumerate(tables):
            move = table.get(padded[i:i+3])
            if move:
                delta, flag = move
                code |= flag
                t = s+delta
                adj.append(t)
                degree[t] += 1
                if t not in parent:
                    parent[t] = s
                    todo.append(t)
        pack_into('<I', signature, s*4, code)
        edges += len(adj)
        if not adj and (not set(x) <= {'0', 'a', '1'} or not legal(x)):
            bad += 1
            if example is None:
                example = []
                while s is not None:
                    example.append(labels[s])
                    s = parent[s]
                example.reverse()

    mobile = cache = 0
    for s in sources:
        if not legal(labels[s]):
            continue
        cache += int(bool(graph[s]))
        visited, stack = set(), [s]
        while stack:
            t = stack.pop()
            if t in visited:
                continue
            visited.add(t)
            if any((b in bright) != (a == '1') for a, b in zip(labels[s], labels[t])):
                mobile += 1
                break
            stack.extend(graph[t])
    out = dict(states=len(graph), edges=edges, bad=bad, mobile=mobile, cache=cache,
               sha256=sha256(signature).hexdigest(), **topology(graph, degree, parent, labels.__getitem__))
    if example is not None:
        out['stop'] = example
    return out


def contacts():
    types = list(map(''.join, product('DE', 'GCW', 'GC')))
    for n in range(3, 7):
        letters = ['0au+yc1-']*2 + ['0au1-']*(n-2)
        for p, q in product(types, repeat=2):
            tables = compile_tables(letters, [p, q], contact)
            predict = sorted([p, q]) in (['DWC', 'ECC'], ['ECC', 'EWC'])
            for dirty in ([True] if n == 6 else [False, True]):
                yield dict(n=n, pair=[p, q], dirty=dirty, predict=predict,
                           **explore(letters, tables, dirty))


if __name__ == '__main__':
    for row in contacts():
        print(json.dumps(row, separators=(',', ':')))
