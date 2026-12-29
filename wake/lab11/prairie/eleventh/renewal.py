"""Long-run effects of equal contact counts. Every forced edit is external."""
from collections import Counter
from functools import cache
from pathlib import Path
from board import W, N, E, S, LIVE
from join import Joined, rating
from totals import rows, key
from single import save

NAMES = "WNES"


def perimeter(h, w):
    for y in range(h):
        yield y*w, W
        yield y*w+w-1, E
    for x in range(w):
        yield x, N
        yield (h-1)*w+x, S


def inject(board, state, cell, side, limit):
    # Probe at most limit contacts. Do not wait for exit from a trapped ray.
    for steps in range(1, limit+1):
        bit = board.bits[cell]
        out = side ^ (3 if state & bit else 1)
        state ^= bit
        cell, side, east, drain = board.wire[cell][out]
        if east >= 0:
            return steps, "touch", state
        if drain != LIVE:
            return steps, ("exit" if steps == limit else "short"), state
    return limit, "held", state


def states(log, initial):
    return [(hit.cell, hit.inlet, initial if k == 0 else log[k-1].state)
            for k,hit in enumerate(log)]


def first_merge(a, b, x, y):
    left = states(a, x)
    right = states(b, y)
    for k, state in enumerate(left):
        if state in right:
            j = right.index(state)
            i,p,v = state
            return [k,j,i,NAMES[p],v]
    return []


def times(log, w, f, first):
    def data(part):
        cols = [a.cell for a in part if a.cell < w and a.outlet == N]
        return [len(part), sum(abs(i-f) for i in cols),len(cols)]
    return [data(log[:first]),data(log)]


def weighted(pair, delay):
    return [t+d+delay*m for t,d,m in pair]


def test(d):
    config = key(d)
    group,h,w,r,f,x = config
    assert group == 3 and d["both"]
    board = Joined(h,w,r,f)
    path = []
    u = board.flight(x, log=path)
    y = u.end
    length = u.length-u.time
    assert y == d["connected"] and u.hole == d["hole"] and length > 0
    others = []
    seen = set()
    z = y
    while z not in seen:
        log = []
        seen.add(z)
        c = board.flight(z,log=log)
        assert rating(u,c) == "fast" and c.touches == 1 and c.length <= u.length
        if not others:
            renew = int(u.cut == x and c.cut == x and c.end == y)
            merge = first_merge(path[:u.time], log[:c.time], x, y)
        others.append(times(log,w,f,c.time))
        z = c.end
    base = times(path,w,f,u.time)
    score = {}
    for delay in (0,1,4):
        old = weighted(base, delay)
        worst = list(map(max,zip(*(weighted(pair, delay) for pair in others))))
        score[str(delay)] = old + worst

    fly = cache(board.flight)
    def probe(state):
        leg = fly(state)
        visited = set()
        v = state
        clean = True
        while v not in visited:
            visited.add(v)
            t = fly(v)
            if rating(u,t) != "fast":
                break
            clean = clean and t.touches == 1 and t.length <= u.length
            v = t.end
        else:
            return [state,leg.time,leg.hole,leg.touches,leg.length,leg.exit,
                    "clean" if clean else "always"]
        return [state,leg.time,leg.hole,leg.touches,leg.length,leg.exit,
                "brief" if rating(u,leg) == "fast" else "no"]

    probe = cache(probe)
    prefix = [probe(hit.state) for hit in path[u.time-1:]]
    assert len(prefix) == length+1 and prefix[0][-1] == "no"
    assert prefix[-1][-1] == "clean" and prefix[-1][0] == y
    before = prefix[-2][0]
    last = path[-1].cell
    assert last == r*w and before ^ board.bits[last] == y
    offset = {str(i):probe(before ^ bit) for i,bit in enumerate(board.bits) if i != last}
    ports = {}
    for cell, side in perimeter(h,w):
        if cell == u.hole*w+w-1 and side == E:
            continue
        steps, fate, new = inject(board, u.cut, cell, side, length)
        same = int(cell == u.hole*w+w-1)
        ports[str(cell)+NAMES[side]] = [steps,fate,same,
            probe(new) if fate in ("exit","held") else []]
    return dict(case=config, strict=int(d["g"] in ("tie","slow")), renew=renew,
                merge=merge, base=base, others=others, score=score, prefix=prefix,
                last=last, offset=offset, ports=ports)


def count(row):
    summary = Counter(starts=1)
    summary["renew"] = row["renew"]
    summary["merge"] = int(bool(row["merge"]))
    p = row["prefix"]
    for a in p:
        summary["prefix_" + a[-1]] += 1
    summary["penult_" + p[-2][-1]] += 1
    if p[-2][-1] == "brief" and p[-2][1] < p[-1][1]:
        summary["penult_reversal"] += 1
    if any(v[-1] == "brief" and v[1] < p[-1][1] for v in p):
        summary["any_reversal"] += 1
    for a in row["offset"].values():
        summary["last_" + a[-1]] += 1
        summary["last_any_" + a[-1]] = 1
    for _, fate, same, a in row["ports"].values():
        tag = ("same_" if same else "other_") + fate
        summary[tag] += 1
        if a:
            summary[tag + "_" + a[-1]] += 1
            summary["has_" + tag] = 1
            summary["has_" + tag + "_" + a[-1]] = 1
    for k,(t,total,fast,full) in row["score"].items():
        summary["fast_" + k] += int(fast < t)
        summary["budget_" + k] += int(full <= total)
        summary["both_" + k] += int(fast < t and full <= total)
    return summary


def main():
    all_cases, sub = Counter(), Counter()
    with Path(__file__).with_name("controls.tsv").open() as f:
        for d in rows(f):
            if d["both"]:
                row = test(d)
                save(row)
                n = count(row)
                all_cases.update(n)
                if row["strict"]:
                    sub.update(n)
    assert (all_cases["starts"],sub["starts"]) == (37,17)
    save(dict(all=all_cases, strict=sub))


if __name__ == "__main__":
    main()
