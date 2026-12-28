"""Summaries by sheet and contact. First examples sorted by seed, then site."""
from collections import Counter
from pathlib import Path
import json


def labels(a, b):
    d, i, u = a
    e, j, v = b
    D, E = d or 999, e or 999
    yield 'born'
    if d:
        yield 'lost'
    if i:
        yield 'current'
    if u:
        yield 'needed'
        if i == u:
            yield 'first_needed'
        if E <= u:
            yield 'kept'
            if E < u and i == u:
                yield 'idle'
                if not j:
                    yield 'both_idle'
        elif not v:
            yield 'alive_never_needed'
    if D > E:
        yield 'longer'
    if D < E:
        yield 'shorter'


def stats(records, ticks):
    out = []
    for k in [2, 3, 4, 5]:
        count, sheets, first = Counter(), Counter(), {}
        on = [0]*ticks
        wins = [0]*ticks
        for rec in records:
            seen = set()
            x, y = rec[k], rec[k ^ 1]
            for t in range(ticks):
                if not x[0] or x[0] > t+1:
                    on[t] += 1
                    wins[t] += int(bool(y[0]) and y[0] <= t+1)
            for (site, _), a, b in zip(rec[1], x[1], y[1], strict=True):
                for tag in labels(a, b):
                    count[tag] += 1
                    seen.add(tag)
                    first.setdefault(tag, [rec[0], site])
            sheets.update(seen)
        out.append(dict(total=len(records), on=on, alone=wins, counts=dict(sorted(count.items())),
                        sheets=dict(sorted(sheets.items())), first=dict(sorted(first.items()))))
    return out


def read(file):
    return list(map(json.loads, Path(file).read_text().splitlines()))


if __name__ == '__main__':
    for x in stats(read('first.jsonl'), 12):
        print(json.dumps(x, separators=(',', ':')))
