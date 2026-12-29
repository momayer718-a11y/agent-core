"""Departure intervals. Only the last k departures can affect the next one."""
from math import lcm
import json


def following(d, h, ready, past_gaps):
    # Newest interval starts at d after the last departure.
    if ready >= d:
        return ready if ready < d+h else None
    best = d
    for gap in reversed(past_gaps):
        edge = best-gap
        if edge <= ready:
            return ready if ready < edge+h else best
        best = edge
    return best


def path(n, k, d, h):
    gaps = []
    for _ in range(k-1):
        gaps.append(following(d, h, 2, gaps))
    seed = sum(gaps)
    seen = {}
    while True:
        key = tuple(gaps[-(k-1):])
        if key in seen:
            prefix = seen[key]
            block = gaps[prefix:]
            return (seed, prefix-(k-1), len(block), sum(block),
                    max(block), sum(min(h, v) for v in block)), gaps
        if len(seen) == 200_000:
            return None, gaps
        seen[key] = len(gaps)
        wait = max(2, n-sum(key))
        delta = following(d, h, wait, key)
        if delta is None:
            return (seed, len(gaps)-(k-1), 0, 1, 0, 0), gaps
        gaps.append(delta)


def physical(n, k, d, h, record, gaps):
    from loop import begin, trace
    sim = trace(n, d, h, begin(n, k)[1])
    if sim is None:
        return None
    seed, extra, count, span, longest, up = record
    p = sim.start
    cycle = len(sim.actions)-p
    transient = sum(gaps[:k-1+extra])
    stop = max(p+1, transient+d+h+1)+lcm(span, cycle)
    present = {0}
    t = 0
    for z in gaps:
        t += z
        present.add(t)
    if count:
        while t < stop:
            for z in gaps[-count:]:
                t += z
                present.add(t)
    for j in range(1, stop):
        i = j-1 if j-1 < p else p+(j-1-p) % cycle
        if (sim.actions[i] & 1) != (j in present):
            return 'departure', j
        if sim.strokes[i] != ((j+1-d) in present):
            return 'roller', j
    a = sim.summary(n)
    if a[2]*span != count*cycle or a[6]*span != up*cycle or a[5] != longest:
        return 'cycle', a
    return ()


def survey():
    for n in range(8, 53):
        catalog, index, rows = [], {}, []
        audits, mismatches, first, late = 0, 0, None, 0
        for k in range(2, n//2+1):
            for d in range(4, n-k+2):
                codes = []
                for h in range(1, n+1):
                    record, gaps = path(n, k, d, h)
                    if record is None:
                        codes.append(None)
                        continue
                    if record not in index:
                        index[record] = len(catalog)
                        catalog.append(record)
                    codes.append(index[record])
                    late += (record[2] > 0) != (n <= record[0]+d+h-1)
                    if n <= 24:
                        check = physical(n, k, d, h, record, gaps)
                        audits += 1
                        if check != ():
                            mismatches += 1
                            if first is None:
                                first = [k, d, h, check]
                rows.append([k, d, codes])
        yield dict(n=n, audited=audits, errors=mismatches, first=first, late=late,
                   catalog=catalog, groups=rows)


if __name__ == '__main__':
    for row in survey():
        print(json.dumps(row, separators=(',', ':')))
