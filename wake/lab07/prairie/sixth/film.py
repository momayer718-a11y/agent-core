"""One event list shared by the erosion treatments. Sites are row-major."""
from random import Random
from math import gcd
from fractions import Fraction
import json


def draw(seed, w, h, wet, ticks):
    rng = Random(seed)
    ids = list(range(w*h))
    rng.shuffle(ids)
    time = dict(zip(ids[:wet], range(1, wet+1)))
    contacts = [(a, max(t, time[a+w])) for a, t in sorted(time.items()) if a+w in time]
    events = []
    for i in range(ticks):
        side = i % 3 == 0
        events.append((side, rng.randrange(h if side else w), rng.randrange(2)))
    return contacts, events


def erode(sites, w, h, event, splash=True, bottom=False):
    side, lane, bit = event
    if side:
        row = range(lane*w, (lane+1)*w)
        ray = reversed(row) if bit else row
    else:
        col = range(lane, w*h, w)
        ray = reversed(col) if bottom else col
    hit = next((v for v in ray if v in sites), None)
    if hit is None:
        return ()
    sites.remove(hit)
    if side or not splash:
        return (hit,)
    step = 1 if bit else -1
    p = hit + step
    while p//w == hit//w:
        if p in sites:
            sites.remove(p)
            return hit, p
        p += step
    return (hit,)


def circuit(sites, w, contacts):
    # -1 left, -2 right. Ignore beads cut off from both bus bars.
    graph = {v: [] for v in sites | {-1, -2}}
    def join(a, b):
        graph[a].append(b)
        graph[b].append(a)
    for v in sites:
        if v % w == 0:
            join(v, -1)
        elif v-1 in sites:
            join(v, v-1)
        if v % w == w-1:
            join(v, -2)
    for v in contacts:
        if v in sites and v+w in sites:
            join(v, v+w)
    return graph


def reach(g, forbidden=None):
    todo, seen = [-1], {-1}
    for v in todo:
        for u in g[v]:
            if u not in seen and forbidden != (v, u) and forbidden != (u, v):
                seen.add(u)
                todo.append(u)
    return seen


def potentials(g, seen):
    # Sparse integer elimination. The Dirichlet matrix is positive definite.
    keys = sorted(seen - {-1, -2})
    rows = {}
    for v in keys:
        row = {u: -1 for u in g[v] if u >= 0}
        row[v] = len(g[v])
        row[-1] = int(-1 in g[v])
        rows[v] = row
    for i, v in enumerate(keys):
        pivot = rows[v]
        for u in keys[i+1:]:
            dest = rows[u]
            if v not in dest:
                continue
            d = gcd(pivot[v], dest[v])
            a, b = pivot[v]//d, dest[v]//d
            tmp = {k: x*a for k, x in dest.items()}
            for k, x in pivot.items():
                tmp[k] = tmp.get(k, 0) - b*x
            rows[u] = {k: x for k, x in tmp.items() if x or k == -1}
    val = {-1: Fraction(1), -2: Fraction(0)}
    for v in reversed(keys):
        r = rows[v]
        val[v] = (Fraction(r[-1]) - sum(x*val[k] for k, x in r.items() if k > v))/r[v]
    return val


def history(w, h, contacts, events, splash=True, bottom=False, trace=None):
    # Death, first nonzero current, first indispensable. Zero = not observed.
    times = [[0, 0, 0] for _ in contacts]
    sites = set(range(w*h))
    outage = 0
    for t, event in enumerate(events, 1):
        removed = erode(sites, w, h, event, splash, bottom) if event else ()
        live = []
        for (v, _), row in zip(contacts, times):
            if not row[0]:
                if v not in sites or v+w not in sites:
                    row[0] = t
                else:
                    live.append((v, row))
        active, critical = [], []
        if not outage:
            g = circuit(sites, w, (v for v, _ in live))
            seen = reach(g)
            if -2 not in seen:
                outage = t
            elif live:
                val = potentials(g, seen)
                for v, row in live:
                    if v in seen and val[v] != val[v+w]:
                        active.append(v)
                        row[1] = row[1] or t
                        if -2 not in reach(g, (v, v+w)):
                            critical.append(v)
                            row[2] = row[2] or t
        if trace is not None:
            trace.append((removed, sorted(sites), active, critical, bool(outage)))
    return [outage, times]


def generate(start=61000, count=2048, w=5, h=4, wet=11, ticks=12, bottom=False):
    for seed in range(start, start+count):
        contacts, events = draw(seed, w, h, wet, ticks)
        quiet = [e if not e[0] else None for e in events]
        yield [seed, contacts] + [history(w, h, contacts, agenda, splash, bottom)
                                 for splash in (True, False) for agenda in (events, quiet)]


def write(records):
    for record in records:
        print(json.dumps(record, separators=(',', ':')))


if __name__ == '__main__':
    write(generate())
