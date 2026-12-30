"""Two arbitrary imprints, a new assembly and the finite travel that it actually uses."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from typing import NamedTuple

from linebook import csvbytes, sign
from rail import unload


RINGS = {"small": (32, 3), "wide": (48, 3), "steep": (48, 5)}
WRITES = (2, 3, 7, 8)
ARMS = ("live", "stops", "gear", "fast", "fresh", "stick", "blank", "wipe", "carry",
        "skip5", "reverse", "no2", "no3", "no7", "no8")
PHASES = (1, 5)
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class Shape(NamedTuple):
    key: str
    n: int
    slope: int
    height: int
    j: int
    k: int
    middle: str


def shapes(tag):
    n, s = RINGS[tag]
    sizes = ((24, 32), range(n), range(n), ("FG", "AG", "FB"))
    for i, params in enumerate(product(*sizes)):
        letter = {"small": "M", "wide": "W", "steep": "S"}[tag]
        yield Shape(letter+str(i).zfill(5), n, s, *params)


@lru_cache(maxsize=None)
def sequence(middle):
    pieces = ("AG", "FB")+("FG", "FG", middle, "AB", "AB")*2
    return tuple(tuple("AFBG".index(p) for p in piece) for piece in pieces)


@lru_cache(maxsize=None)
def mark(n, s, h, center):
    return tuple(max(0, h-s*min(abs(i-center), n-abs(i-center)))
                 for i in range(0, n, n//4))


def clearances(shape, arm):
    """Only the four quarter points can meet the front pins.

    The full ring can receive a ridge anywhere. Operations after the write have no
    lateral coupling, so it suffices to evolve the four reachable coordinates.
    """
    n, s, h = shape.n, shape.slope, shape.height
    j, k = shape.j, shape.k
    if arm == "reverse":
        j, k = k, j
    deposits = {i: mark(n, s, h, j if i in (2, 7) else k)
                for i in WRITES if arm not in ("blank", "no"+str(i))}
    r = [0, 0, 0, 0]
    seen = []
    for i, (a, b) in enumerate(sequence(shape.middle)):
        r = [max(v-2, 0) for v in r]
        seen.append((r[a], r[b]))
        if arm == "wipe":
            r[a] = r[b] = 0
        elif arm != "carry" and not (arm == "skip5" and i == 5):
            r[a] = max(0, r[a]-12)
            r[b] = max(0, r[b]-13)
        if i in deposits:
            r = [max(v, q) for v, q in zip(r, deposits[i])]
    return tuple(seen)


def spring(u, v):
    return u*u+v*v <= 32


class Route(NamedTuple):
    gap: tuple
    mode: str
    entry: tuple
    fits: tuple


def route(contact, arm):
    events = []
    entries, fits = [], []
    for i, (a, b) in enumerate(contact):
        u, v = max(12-a, 0), max(13-b, 0)
        safe = u <= 4 and v <= 4
        if arm in ("gear", "fast", "blank"):
            direct = arm == "fast"
        elif arm == "stops":
            direct = safe
        elif arm == "fresh":
            direct = spring(12, 13)
        elif arm == "stick" and events and events[-1] != "g":
            direct = True
        else:
            direct = spring(u, v)
        duration = 6 if not direct else 4 if safe else 10
        entries.append(duration + 2*int(arm != "blank" and i in WRITES))
        events.append("g" if not direct else "f" if safe else "j")
        fits.append(safe)
    return Route(contact, "".join(events), tuple(entries), tuple(fits))


def replay(shape):
    normal = clearances(shape, "live")
    return {name: route(normal if name in ARMS[:6] else clearances(shape, name), name)
            for name in ARMS}


def encoded(seq):
    return "x"+"".join(DIGITS[t] for t in seq)


def compact(key, path):
    return dict(key=key, left=encoded(t[0] for t in path.gap),
                right=encoded(t[1] for t in path.gap), mode=path.mode, entry=encoded(path.entry))


def minutes():
    return [dict(d=d, entry=t, a=u, b=v, c=w)
            for d, t in product(PHASES, range(4, 13, 2)) for u, v, w in [unload(t, d)]]


def score(shape, runs, d):
    live = runs["live"]
    now = [unload(t, d) for t in live.entry]
    old = [unload(t, d) for t in runs["gear"].entry]
    forced = [unload(t, d) for t in runs["fast"].entry]
    useful = all(live.mode[i] == "g" and sign(old[i], forced[i]) == "g" and
                 old[i][0] < forced[i][0] for i in (0, 1))
    effects = [sign(new, ref) for new, ref in zip(now, old)]
    alone = "".join(sign(quick, ref) for quick, ref in zip(forced, old))
    joint = [live.mode[i] == "f" and all(runs["no"+str(j)].mode[i] == "g"
                                         for j in (i-3, i-2)) for i in (5, 10)]
    single = [live.mode[i:i+2] == "fg" for i in (5, 10)]
    local = all(joint) and all(single) and live.mode.count("g") == 10
    success = useful and local and effects.count("g") == 2 and "h" not in effects
    needed = success and runs["skip5"].mode[6] == "f"
    change = [sum(a[j]-b[j] for a, b in zip(now, old)) for j in range(3)]
    return dict(key=shape.key, d=d, old=int(useful), joint=int(joint[0]), again=int(joint[1]),
                once=int(single[0]), repeat=int(live.mode[5:7] == "ff"), local=int(local),
                success=int(success), needed=int(needed), moves=12-live.mode.count("g"),
                jams=live.mode.count("j"), potential=alone.count("g"), used=effects.count("g"),
                harm=effects.count("h"), change_a=change[0], change_b=change[1],
                change_c=change[2], if_direct=alone)


def consume(account, runs):
    # These pair frequencies do not depend on b's phase.
    gear = runs["gear"].entry
    live = runs["live"]
    first = next((i for i, tag in enumerate(live.mode) if tag != "g"), None)
    for name, path in runs.items():
        old = runs["blank"].entry if name == "gear" else gear
        account[name, "all"].update(zip(path.entry, old))
    for i, (entry, default) in enumerate(zip(live.entry, gear)):
        period = ("none" if first is None else "before" if i < first else
                  "at" if i == first else "after")
        account["live", period][entry, default] += 1
    for i in WRITES:
        account["gear", "charge"][gear[i], runs["blank"].entry[i]] += 1


def ledger(account):
    entries = []
    for (arm, window), histogram in sorted(account.items()):
        for d in PHASES:
            for j, side in enumerate("abc"):
                costs = Counter()
                for (p, q), n in histogram.items():
                    u, v = unload(p, d)[j], unload(q, d)[j]
                    limit = 12 if j == 0 else 3
                    costs.update(jobs=n, change=(u-v)*n, saved=max(0, v-u)*n, lost=max(0, u-v)*n,
                                 slower=n*int(u > v), faster=n*int(u < v), total=u*n,
                                 late=n*int(u > limit), late_diff=n*((u > limit)-(v > limit)))
                    costs["worst"] = max(costs["worst"], u)
                entries.append(dict(arm=arm, ref="blank" if arm == "gear" else "gear",
                                    window=window, d=d, side=side, **costs))
    return entries


def study(tag):
    rows, account = defaultdict(list), defaultdict(Counter)
    for shape in shapes(tag):
        rows["settings"].append(shape._asdict())
        runs = replay(shape)
        for name, path in runs.items():
            rows[name].append(compact(shape.key, path))
        for d in PHASES:
            rows["scores"].append(score(shape, runs, d))
        consume(account, runs)
    required = 6144 if tag == "small" else 13824
    if len(rows["settings"]) != required:
        raise ArithmeticError("incomplete backing positions")
    rows["bills"] = ledger(account)
    rows["times"] = minutes()
    return {tag+"_"+name+".csv": csvbytes(data) for name, data in rows.items()}
