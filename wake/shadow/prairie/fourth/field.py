import hashlib
import itertools
import json

orders = sorted(set(map(''.join, itertools.permutations('00001111'))))


def lag(s):
    return max(abs(i - 2*s[:i].count('1')) for i in range(1, 9))


def table(n):
    return [sorted(range(12), key=lambda j: hashlib.sha256(
        f'{n}/{i}/{j}'.encode()).digest()) for i in range(14)]


def play(t, s):
    stock = set(range(12))
    tracks = [[], []]
    for a in map(int, s):
        path = tracks[a]
        i = path[-1] if path else 12+a
        j = next(x for x in t[i] if x in stock)
        stock.remove(j)
        path.append(j)
    return ''.join('0123456789ab'[x] for path in tracks for x in path)


def first(n):
    t = table(n)
    return [n, play(t,'0000')+play(t,'1111'), *(play(t,s) for s in orders)]


def both(p):
    return min(p[:4]) < '2' and min(p[4:]) < '2'


def groups():
    return [[orders.index(s) for s in ('01'*4,'10'*4)]] + [
        [i for i,s in enumerate(orders) if lag(s)<=k] for k in range(1,5)]


if __name__ == '__main__':
    for n in range(4096):
        print(json.dumps(first(n), separators=(',',':')))
