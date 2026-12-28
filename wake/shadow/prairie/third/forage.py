"""Print one JSON record per map. Paths always in A,B order."""
import hashlib
import json


def rankings(n):
    return [sorted(range(12), key=lambda j: hashlib.sha256(
        f'{n}/{i}/{j}'.encode()).digest()) for i in range(14)]


def walk(table, order, shared):
    stock = [set(range(12)), set(range(12))]
    if shared:
        stock[1] = stock[0]
    path = [[], []]
    for a in order * 4:
        pos = path[a][-1] if path[a] else 12 + a
        fruit = next(j for j in table[pos] if j in stock[a])
        stock[a].remove(fruit)
        path[a].append(fruit)
    return path


def record(n):
    table = rankings(n)
    return dict(n=n, solo=[walk(table, [a], False)[a] for a in range(2)],
                ab=walk(table, [0, 1], True), ba=walk(table, [1, 0], True),
                private_ab=walk(table, [0, 1], False),
                private_ba=walk(table, [1, 0], False))


if __name__ == '__main__':
    for n in range(4096):
        print(json.dumps(record(n), separators=(',', ':')))
