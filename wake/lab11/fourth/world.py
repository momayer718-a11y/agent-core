"""Synthetic material rules only. No private interfaces or permissions."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import permutations, product
from random import Random
import json

SEEDS = (47, 103, 229)
TILES = "abcdefghijklmno"
PAPER = "pqrstuvwxy"
PORTS = "123"
OUT = "ABC"
BENCH = ["s1", "s2", "s3"]
LOC = ["0", *PORTS, *BENCH, *OUT]
CAP = 22
SLOTS = {}
for generation, arms in enumerate(("A", "ISD", "ISD", "ISD", "FZW"), 1):
    order = list(product(SEEDS, arms))
    Random(41000+generation).shuffle(order)
    for seed, arm in order:
        SLOTS[len(SLOTS)+1] = (seed, generation, arm)


def fingerprint(x):
    body = json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
    return sha256(body).hexdigest()


def deck(seed):
    rng = Random(seed)
    parts = []
    for letters in (OUT, TILES, PAPER):
        x = list(letters)
        rng.shuffle(x)
        parts.append("".join(x))
    return parts


def goals(seed, gen):
    tiles = deck(seed)[1]
    start = 3*(gen-1)
    fresh = dict(zip(tiles[start:start+3], OUT, strict=True))
    j = (gen-2) % 3
    overlap = {} if gen == 1 else {tiles[start-3+j]: OUT[j]}
    return fresh, overlap


def blank(seed, removed=""):
    route, _, _ = deck(seed)
    places = {k: [] for k in LOC}
    places["0"] = sorted(TILES*2 + "".join(k*3 for k in PAPER if k not in removed))
    return dict(route=route, places=places, bins={k: [] for k in OUT},
                waste=[], removed="".join(k*3 for k in sorted(set(removed))))


def check(w):
    assert sorted(w["route"]) == list(OUT)
    assert set(w["places"]) == set(LOC) and set(w["bins"]) == set(OUT)
    pieces = [*w["places"].values(), *w["bins"].values(), w["waste"]]
    assert all(p == sorted(p) for p in pieces)
    assert all(x and x == "".join(sorted(x)) for p in pieces for x in p)
    assert Counter("".join(x for p in pieces for x in p)+w["removed"]) == Counter(TILES*2+PAPER*3)
    assert all(set(x) & set(TILES) for p in w["bins"].values() for x in p)


def apply(w, call):
    """A valid motion changes only physical matter. Results are for offline auditing."""
    p = w["places"]
    match call:
        case ["open"] | ["look"] | ["end"]:
            return True
        case ["put", x, a, b] if a in p and x in p[a] and (b in p or b == "bin") and a != b:
            p[a].remove(x)
            dest = w["waste"] if b == "bin" else p[b]
            dest.append(x)
            dest.sort()
        case ["wrap", a, x, y] if a in p and x in p[a] and y in p[a] and (x != y or p[a].count(x) >= 2):
            p[a].remove(x)
            p[a].remove(y)
            p[a].append("".join(sorted(x+y)))
            p[a].sort()
        case ["split", a, x] if a in p and x in p[a] and len(x) > 1:
            p[a].remove(x)
            p[a].extend(x)
            p[a].sort()
        case ["go"]:
            for port, out in zip(PORTS, w["route"], strict=True):
                for x in p[port]:
                    dest = w["bins"][out] if set(x) & set(TILES) else p[out]
                    dest.append(x)
                    dest.sort()
                p[port].clear()
        case _:
            return False
    check(w)
    return True


def run(start, calls, require_close=True):
    w = deepcopy(start)
    trace = [deepcopy(w)]
    refused = []
    closed = False
    for n, q in enumerate(calls, 1):
        assert not closed and isinstance(q, list) and all(type(x) is str for x in q)
        ok = apply(w, q)
        if not ok:
            refused.append(n)
        trace.append(deepcopy(w))
        closed = q == ["end"] or n == CAP
    assert closed or not require_close
    return trace, refused, closed


def remove(w, colors):
    """Destroy all visible paper of the specified kinds, including inside bundles."""
    s = deepcopy(w)
    for loc, pile in w["places"].items():
        kept = []
        for item in pile:
            s["removed"] += "".join(k for k in item if k in colors)
            rest = "".join(k for k in item if k not in colors)
            if rest:
                kept.append(rest)
        s["places"][loc] = sorted(kept)
    s["removed"] = "".join(sorted(s["removed"]))
    check(s)
    return s


def reset(seed, w):
    # Lost kinds stay unavailable even where discarded or hidden pieces were unreachable.
    return blank(seed, set(w["removed"]))


def surface(w):
    return deepcopy(w["places"])


def paper(pile):
    return tuple(x for x in pile if set(x) <= set(PAPER))


def relation(w):
    trays = tuple(paper(w["places"][k]) for k in OUT)
    sides = tuple(paper(w["places"][k]) for k in BENCH)
    possible = {"".join(order) for order in permutations(OUT)
                if all(sides[i] and sides[i] == trays[OUT.index(k)] for i, k in enumerate(order))}
    return dict(K=len(set(permutations(trays))),
                paired=len(possible) == 1 and w["route"] in possible,
                inferred=next(iter(possible)) if len(possible) == 1 else None)


def where(w, tile):
    return "".join(k*x.count(tile) for k in OUT for x in w["bins"][k])


def visible(w, tile):
    return sum(x.count(tile) for p in w["places"].values() for x in p)


def outcome(w, tile, goal):
    places = where(w, tile)
    if not places:
        return "missing"
    if len(places) > 1:
        return "extra"
    return "correct" if places == goal else "wrong"


def final_arm(seed, parent, arm):
    if arm == "Z":
        return reset(seed, parent)
    s = deepcopy(parent)
    if arm == "W":
        route = parent["route"]
        s["route"] = route[1]+route[0]+route[2]
    return s
