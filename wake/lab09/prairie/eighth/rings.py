"""Enumerate terminal components by iterative Kosaraju."""
import csv
import sys


def graph(n, rule, width):
    edges = []
    for x in range(1 << n):
        row = []
        for i in range(n):
            a, b, c = ((x >> (j % n)) & 1 for j in (i-1, i, i+1))
            k = 2*a+c if width == 2 else 4*a+2*b+c
            if b != (rule >> k) & 1:
                row.append(x ^ (1 << i))
        edges.append(row)
    return edges


def sinks(edges):
    back = [[] for _ in edges]
    for x, row in enumerate(edges):
        for y in row:
            back[y].append(x)
    seen, order = set(), []
    for v in range(len(edges)):
        stack = [v]
        while stack:
            x = stack.pop()
            if x < 0:
                order.append(~x)
            elif x not in seen:
                seen.add(x)
                stack.append(~x)
                stack.extend(edges[x])
    for v in reversed(order):
        if v not in seen:
            continue
        group = {v}
        seen.remove(v)
        stack = [v]
        while stack:
            for y in back[stack.pop()]:
                if y in seen:
                    group.add(y)
                    seen.remove(y)
                    stack.append(y)
        if all(y in group for x in group for y in edges[x]):
            yield group


def classify(n, rule, width):
    fixed, partial, active = 0, 0, []
    edges = graph(n, rule, width)
    for group in sinks(edges):
        if len(group) == 1:
            fixed += 1
        elif all(len({(x >> i) & 1 for x in group}) == 2 for i in range(n)):
            active.append(group)
        else:
            partial += 1
    return fixed, partial, active, edges


def rows(width):
    yield ['n','rule','fixed','partial','active_sizes']
    for n in range(3,11):
        for r in range(1 << (1 << width)):
            f,p,a,_ = classify(n,r,width)
            yield [n,r,f,p,' '.join(map(str,sorted(map(len,a))))]


if __name__ == '__main__':
    csv.writer(sys.stdout, lineterminator='\n').writerows(rows(int(sys.argv[1])))
