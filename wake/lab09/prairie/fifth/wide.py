"""The enlarged census. Keep complete lookup even for non-spanning subsets."""
from census import (table, templates, cells, details, ones, subs, budget,
                    NAMES, START, process_time)
from collections import Counter, defaultdict
import json

EDGES = (31, 31 << 15, 33825, 33825 << 4)


def spans(n):
    return all(n & e for e in EDGES)


def can(s, a, labels):
    todo, seen = [s], {s}
    for m in todo:
        for z in ones(m ^ a):
            t = m ^ z
            if t not in seen and labels[t] == labels[s]:
                todo.append(t)
                seen.add(t)
    return a in seen


def study():
    tags, _ = templates(5)
    labels, after = table(5, tags)
    ids = {x: i+1 for i, x in enumerate(sorted(set(labels)-{0}))}
    targets = [[tags[x], list(cells(x))] for x in ids]
    centers = {x: list(cells(x))[1] for x in ids if tags[x] == 'blinker'}
    starts = 0
    stats = {k: [0, 0] for k in NAMES}
    rows, hits, loose = [], [], []
    blocks = {}
    for s, x in enumerate(labels):
        wide = spans(s)
        starts += wide
        if not x:
            continue
        rows.append([s, ids[x]])
        if not wide:
            continue
        name = tags[x]
        stats[name][0] += 1
        stats[name][1] += (1 << (s.bit_count()-1))-1
        if name == 'block':
            keep = [z for z in ones(s) if labels[s ^ z] == x]
            early = sum(after[s ^ z] == after[s] for z in keep)
            blocks[s] = [early, len(keep)-early]
        for p in subs(s ^ (1 << (s.bit_length()-1))):
            q = s ^ p
            if labels[p] == labels[q] == x:
                r = details(p, q, s, 5, labels)
                hits.append(r + [can(s, p, labels), can(s, q, labels)])
            if x in centers and centers.get(labels[p]) == centers[x] == centers.get(labels[q]):
                loose.append([s, p, q])
        budget()
    matched = {r[0] for r in hits}
    counts = defaultdict(lambda: [0]*4)
    exceptions = []
    for s, (a, b) in blocks.items():
        offset = 0 if s in matched else 2
        counts[s.bit_count()][offset] += int(a+b == 0)
        counts[s.bit_count()][offset+1] += 1
        if not offset and a+b:
            exceptions.append([s, a, b])
    return dict(spanning=starts, stats=stats, targets=targets, rows=rows,
                hits=sorted(hits), loose=sorted(loose), layers=sorted(counts.items()),
                exceptions=exceptions)


def report(d):
    print(d['spanning'], d['stats'], len(d['rows']))
    labels = {s: d['targets'][i-1][0] for s, i in d['rows']}
    for name in NAMES:
        h = [r for r in d['hits'] if labels[r[0]] == name]
        print(name, len(h), len(set(r[0] for r in h)), Counter(r[3] for r in h),
              *(Counter(sum(r[i:i+2]) for r in h) for i in (4, 6, 8)))
        print(h[:3])
    print('loose', len(d['loose']), len(set(r[0] for r in d['loose'])))
    print('layers', d['layers'])
    print('exceptions', len(d['exceptions']), Counter((a, b) for s, a, b in d['exceptions']))
    print('CPU seconds', process_time()-START)


if __name__ == '__main__':
    d = study()
    with open('wide.json', 'x') as f:
        json.dump(d, f, separators=(',', ':'))
        print(file=f)
    report(d)
