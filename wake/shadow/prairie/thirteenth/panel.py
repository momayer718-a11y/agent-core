"""Synthetic move panels. Rows are effects on all starting positions."""
from functools import cache
from itertools import combinations, permutations


def digits(items):
    return ''.join(map(str,items))


def row(*items):
    return ','.join(map(str,items))


@cache
def positions(n):
    return tuple(combinations(range(n),2))


@cache
def namings(n):
    return tuple(permutations(range(n)))


def edges(n,code):
    result = []
    for (i,j),letter in zip(positions(n),code,strict=True):
        if letter in 'FB':
            result.append((i,j))
        if letter in 'RB':
            result.append((j,i))
        if letter not in 'FRB':
            raise ValueError(letter)
    return tuple(sorted(result))


def encode(n,arcs):
    ways = set(arcs)
    if any((i,j) not in ways and (j,i) not in ways for i,j in positions(n)):
        raise ValueError('missing pair')
    return ''.join(('B' if (j,i) in ways else 'F') if (i,j) in ways else 'R'
                   for i,j in positions(n))


def relabel(code,perm):
    return encode(len(perm),((perm[a],perm[b]) for a,b in edges(len(perm),code)))


def orbit(n,code):
    aliases,autos = set(),[]
    for p in namings(n):
        new = relabel(code,p)
        if new==code:
            autos.append(p)
        aliases.add(new)
    if len(aliases)*len(autos)!=len(namings(n)):
        raise ValueError('orbit size')
    return aliases,autos


def connected(n,arcs):
    paths = [1<<i for i in range(n)]
    for a,b in arcs:
        paths[a] |= 1<<b
    for k in range(n):
        for i in range(n):
            if paths[i] & (1<<k):
                paths[i] |= paths[k]
    return all(v==(1<<n)-1 for v in paths)


def transport(effect,p):
    out = bytearray(len(p))
    for i,y in enumerate(effect):
        out[p[i]] = p[y]
    return bytes(out)


def word_string(word):
    return '.'.join(digits(e) for e in word)
