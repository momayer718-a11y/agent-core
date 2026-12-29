"""Observe only late exits. Compare cyclic words and test for signed drift."""
from fractions import Fraction
from itertools import product
from prior import PERIODS, images
from switches import WORDS, drive, machine


def tail(table, state, period):
    seen = {}
    exits = ''
    while state not in seen:
        seen[state] = len(exits)
        state, word = drive(table, state, period)
        exits += word
    start = seen[state]
    loop = exits[start:]
    length = (loop + loop).find(loop, 1)
    root = loop[:length]
    phase = -start % length
    aligned = root[phase:] + root[:phase]
    shape = min(root[i:] + root[:i] for i in range(length))
    return aligned, shape, Fraction(root.count('A'), length)


def tests(table, left, right, word):
    x = [tail(table, a, word) for a in sorted(left)]
    y = [tail(table, b, word) for b in sorted(right)]
    marks = [not {p[i] for p in x} & {p[i] for p in y} for i in range(3)]
    assert marks == sorted(marks, reverse=True)
    return '.TCR'[sum(marks)], x, y


def graph(table, starts):
    todo = sorted(starts)
    incoming = {v: [] for v in todo}
    edges = {}
    for u in todo:
        a, b = u
        edges[u] = []
        for (x, i), (y, j) in zip(table[a], table[b]):
            v = x, y
            if v not in incoming:
                incoming[v] = []
                todo.append(v)
            incoming[v].append(u)
            edges[u].append((v, j - i))  # left exits in world one minus world two
    return incoming, edges


def components(incoming, edges):
    order = []
    seen = set()
    for start in incoming:
        if start in seen:
            continue
        stack = [(start, 0)]
        seen.add(start)
        while stack:
            u, k = stack.pop()
            if k == len(incoming[u]):
                order.append(u)
                continue
            stack.append((u, k + 1))
            v = incoming[u][k]
            if v not in seen:
                seen.add(v)
                stack.append((v, 0))
    label = {}
    for start in reversed(order):
        if start in label:
            continue
        members = [start]
        label[start] = start
        for u in members:
            for v, _ in edges[u]:
                if v not in label:
                    label[v] = start
                    members.append(v)
        yield members


def obstructions(table, left, right):
    starts = set(product(left, right))
    incoming, edges = graph(table, starts)
    visible, drift = set(), set()
    for members in components(incoming, edges):
        part = set(members)
        height = {members[0]: 0}
        for u in members:
            for v, weight in edges[u]:
                if v in part:
                    if weight:
                        visible.add(u)
                    if height.setdefault(v, height[u] + weight) != height[u] + weight:
                        drift.add(u)
        assert len(height) == len(part)

    def missing(good):
        frontier = list(good)
        for u in frontier:
            for v in incoming[u]:
                if v not in good:
                    frontier.append(v)
                    good.add(v)
        return sorted(starts - good)
    silence = missing(visible)
    bounded = missing(drift)
    assert visible >= drift
    return silence, bounded


def first(bad):
    return ','.join(map(str, bad[0])) if bad else '-'


def main():
    print('rule n pairs cannot_repeat first_pair bounded first_pair periods')
    samples = {}
    for n in range(1, 9):
        for rule in product(range(4), repeat=4):
            table = machine(rule, n)
            if any(None in row for row in table):
                continue
            left, right = images(table, WORDS[0])[-1]
            if not left.isdisjoint(right):
                continue
            silent, bounded = obstructions(table, left, right)
            name = ''.join(map(str, rule))
            flags = ''
            for w in PERIODS:
                mark, x, y = tests(table, left, right, w)
                flags += mark
                assert not silent or mark == '.'
                assert not bounded or mark != 'R'
                for tag in 'TCR':
                    if '.TCR'.index(mark) >= '.TCR'.index(tag) and tag not in samples:
                        samples[tag] = (name, n, w, sorted(left), sorted(right), x, y)
            print(name, n, len(left) * len(right), len(silent), first(silent),
                  len(bounded), first(bounded), flags, flush=True)
    for tag, (name, n, w, l, r, x, y) in samples.items():
        print('case', tag, name, n, w)
        for letter, states, outputs in (('U', l, x), ('V', r, y)):
            for i, data in zip(states, outputs):
                print(letter, i, *data)


if __name__ == '__main__':
    main()
