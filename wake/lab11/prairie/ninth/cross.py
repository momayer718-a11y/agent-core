"""Independent comparisons with the stored census, at state and row level."""
from collections import Counter, deque
from fractions import Fraction
from itertools import product
from pathlib import Path
from join import go, rows
import switches
from flowcheck import audit

ROOT = Path(__file__).resolve().parent
WORDS = [('AABABB', 'ABAABB'), ('AAABBB', 'BBBAAA')]
PERIODS = [''.join(w) for k in range(1, 5) for w in product('AB', repeat=k)]


def read(name, columns):
    result = {}
    for line in (ROOT / (name + '.txt')).read_text().splitlines():
        if line[0] in '0123':
            row = line.split()
            key = tuple(row[:columns])
            assert key not in result
            result[key] = row[columns:]
    return result


def classify(table, starts):
    # Moore refinement gives first observable depth. At a fixed point
    # the unresolved pairs produce identical outputs under every finite word.
    colour = [0] * len(table)
    unresolved = {tuple(sorted(p)) for p in starts if p[0] != p[1]}
    depth = {}
    for t in range(1, len(table) + 1):
        names = {}
        refined = []
        for (a, i), (b, j) in table:
            key = i, j, colour[a], colour[b]
            refined.append(names.setdefault(key, len(names)))
        for p in list(unresolved):
            if refined[p[0]] != refined[p[1]]:
                depth[p] = t
                unresolved.remove(p)
        if refined == colour or not unresolved:
            break
        colour = refined

    # Greatest fixed point: keep a pair if a new disagreement can occur,
    # followed by a pair still in the candidate set. No SCCs are used.
    queue = list(depth)
    parents = {p: [] for p in queue}
    marked = []
    for p in queue:
        for (a, i), (b, j) in zip(table[p[0]], table[p[1]]):
            if a == b:
                continue
            q = (a, b) if a < b else (b, a)
            if q not in parents:
                queue.append(q)
                parents[q] = []
            parents[q].append(p)
            if i != j:
                marked.append((p, q))
    keep = set(parents)
    while True:
        new = {p for p, q in marked if q in keep}
        frontier = list(new)
        for p in frontier:
            for q in parents[p]:
                if q not in new:
                    new.add(q)
                    frontier.append(q)
        if new == keep:
            break
        assert new < keep
        keep = new
    return [(depth.get(tuple(sorted(p)), 0), tuple(sorted(p)) in keep) for p in starts]


def lifetimes(f):
    # Maximal incoming path length to each state. Surviving cycle vertices
    # are assigned a sentinel N, strictly above every finite length.
    n = len(f)
    incoming = Counter(f)
    queue = deque(i for i in range(n) if not incoming[i])
    life = [0] * n
    while queue:
        i = queue.popleft()
        j = f[i]
        life[j] = max(life[j], life[i] + 1)
        incoming[j] -= 1
        if not incoming[j]:
            queue.append(j)
    return [n if incoming[i] else life[i] for i in range(n)]


def eventual(table, period):
    # Walk each functional graph once. Label every state by its eventual
    # periodic output, keeping the phase at the start of its probe cycle.
    f = [go(table, x, period) for x in range(len(table))]
    labels = {}
    for root in range(len(table)):
        if root in labels:
            continue
        path = []
        seen = {}
        u = root
        while u not in labels and u not in seen:
            seen[u] = len(path)
            path.append(u)
            u = f[u][0]
        if u in seen:
            sequence = ''.join(f[v][1] for v in path[seen[u]:])
            for size in range(1, len(sequence) + 1):
                if len(sequence) % size == 0 and sequence[:size] * (len(sequence) // size) == sequence:
                    break
            labels[u] = sequence[:size]
        for v in reversed(path):
            s = labels[f[v][0]]
            k = len(period) % len(s)
            labels[v] = s[-k:] + s[:-k]
    return [labels[x] for x in range(len(table))]


def cutoff(lives, labels):
    n = len(labels)
    maxima = [{}, {}]
    for side in range(2):
        for lab, life in zip(labels, lives[side]):
            maxima[side][lab] = max(maxima[side].get(lab, 0), life)
    last = max(min(v, maxima[1][lab]) for lab, v in maxima[0].items())
    return last + 1 if last < n else 0


def expected(lives, probes):
    n = len(lives[0])
    end = 1 + max([0] + [d for row in lives for d in row if d < n])
    sets = [{i for i, d in enumerate(row) if d == n} for row in lives]
    def sizes(h):
        a, b = [{i for i, d in enumerate(row) if d >= h} for row in lives]
        return ','.join(map(str, (len(a), len(b), len(a & b))))
    h = cutoff(lives, range(n))
    levels = [cutoff(lives, labels) for labels in probes] if h else [0] * len(PERIODS)
    best = min((v for v in levels if v), default=0)
    first = PERIODS[levels.index(best)] if best else '-'
    return list(map(str, [end, sizes(1), sizes(end), h, best, first, *levels])), sets


def marks(states, probes):
    flags = ''
    for labels in probes:
        left, right = [{labels[x] for x in side} for side in states]
        def rate(w):
            return Fraction(w.count('A'), len(w))
        if left & right:
            flags += '.'
        elif any(len(x) == len(y) and x in y + y for x in left for y in right):
            flags += 'T'
        elif set(map(rate, left)) & set(map(rate, right)):
            flags += 'C'
        else:
            flags += 'R'
    return flags


def main():
    counts = Counter()
    errors = Counter()
    first = {}
    def compare(kind, key, a, b):
        counts[kind] += 1
        if a != b:
            errors[kind] += 1
            first.setdefault(kind, (key, a, b))

    original = read('switches', 2)
    prior = read('prior', 3)
    late = read('late', 2)
    for rule in product(range(4), repeat=4):
        code = ''.join(map(str, rule))
        for n, table in rows(rule, 8):
            key = code, str(n)
            base = switches.machine(rule, n)
            for x in range(len(base)):
                for i in range(2):
                    compare('entry', (*key, x, i), table[x][i], base[x][i])
            loops = sum(edge is None for row in table for edge in row)
            raw = original.pop(key)
            compare('admission', key, raw[:4], list(map(str, [
                int(rule[0::2] == rule[1::2]), int(len(set(rule)) == 4),
                loops, 0 if loops else len(table)])))
            if loops:
                continue
            pairs = [[tuple(go(table, x, w)[0] for w in words)
                      for x in range(len(table))] for words in WORDS]
            all_pairs = pairs[0] + pairs[1]
            dist, repeat = switches.analyse(base, all_pairs)
            results = classify(table, all_pairs)
            for i, p in enumerate(all_pairs):
                compare('read', (*key, i), results[i], (dist.get(p, 0), p in repeat))
            probes = None
            for j, group in enumerate(pairs):
                k = (*key, str(j))
                subset = results[j * len(group):(j + 1) * len(group)]
                hist = Counter(d for d, _ in subset if d)
                different = sum(x != y for x, y in group)
                total = sum(hist.values())
                aggregate = [different, hist[1], total, different - total,
                             sum(flag for _, flag in subset),
                             ','.join(str(hist[i]) for i in range(1, max(hist, default=0) + 1)) or '-']
                compare('census', k, list(map(str, aggregate)), raw[4 + 6*j:10 + 6*j])
                lives = [lifetimes(f) for f in zip(*group)]
                if probes is None and cutoff(lives, range(len(table))):
                    probes = [eventual(table, period) for period in PERIODS]
                report, states = expected(lives, probes)
                compare('unknown', k, report, prior.pop(k))
                if j == 0 and states[0].isdisjoint(states[1]):
                    entry = late.pop(key)
                    compare('late', k, marks(states, probes), entry[-1])
                    compare('flows', k, audit(table, states), entry[:-1])
    assert not original and not prior and not late
    print('check comparisons errors')
    for kind in sorted(counts):
        print(kind, counts[kind], errors[kind])
        if kind in first:
            print('first', kind, *first[kind])
    assert not errors


if __name__ == '__main__':
    main()
