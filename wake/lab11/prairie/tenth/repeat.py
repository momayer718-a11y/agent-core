"""Recurrent cut, changed phase, transplants and first-trip write inhibition."""
from collections import Counter
from rail import Row, TARGET, SOURCE, LOOP, S, L


def inhibited(row, x, cut, frozen):
    # Leave the physical obstruction in place, inhibit writes on this trip only.
    n = row.n
    i = port = 0
    trace = []
    seen = set()
    while (x, i, port) not in seen:
        seen.add((x, i, port))
        mask = 1 << (2 * n - 1 - i)
        old = int(bool(x & mask))
        step = i * 3 + (L + old if port == S else S)
        trace.append(step)
        if not (mask & frozen) and old != row.rule[2 * port + old]:
            x ^= mask
        edge, j, incoming = row.links[step]
        if edge < 0:
            return (SOURCE if edge == -1 else TARGET), x, tuple(trace)
        if edge == cut:
            port = step % 3
        else:
            i, port = j, incoming
    return LOOP, x, tuple(trace)


def bits(row, path):
    return sum(1 << (2 * row.n - 1 - i) for i in {step // 3 for step in path})


def compare(a, b):
    if a[0] != TARGET:
        return 'control_' + a[0]
    if not a[4]:
        return 'miss'
    if b[0] != TARGET:
        return b[0]
    return 'fast' if len(b[2]) < len(a[2]) else 'slow' if len(b[2]) > len(a[2]) else 'same'


def repeated(row, e):
    x, cut, p, base, cost = e[:5]
    z = row.normal[x][1]
    now = x
    seen = {}
    lengths = []
    while now not in seen:
        assert row.silent(x, now)
        seen[now] = len(lengths)
        dest, a, path, _, _ = row.travel(now, cut)
        if dest != TARGET:
            return dest, -1, lengths
        lengths.append(len(path))
        if not row.silent(z, a):
            return 'visible', -1, lengths
        now = row.ordinary(a, 2 * p - 1)
    return 'cycle', seen[now], lengths


def phases(row, e):
    x, cut, p, _, _, a, y = e[:7]
    outcomes = []
    u, v = x, y
    for _ in range(p):
        assert row.silent(u, v)
        outcomes.append(compare(row.travel(u, cut), row.travel(v, cut)))
        u, v = row.normal[u][1], row.normal[v][1]
    seen = {}
    checks = []
    while y not in seen:
        seen[y] = len(checks)
        checks.append(compare(row.travel(x, cut), row.travel(y, cut)))
        y = row.ordinary(y, p)
    return outcomes, checks, seen[y]


def intervene(row, e):
    x, cut, p, base, cost, a, y = e[:7]
    z = row.normal[x][1]
    first, goal = row.travel(x, cut), row.travel(y, cut)
    diff = x ^ y
    initial = z ^ a
    on_path = bits(row, first[2])
    normal = bits(row, row.normal[x][2])
    endpoints = bits(row, [step for step, link in enumerate(row.links) if link[0] == cut])
    assert diff
    sufficient, faster, frozen = [], [], []
    sub = diff
    while sub:
        u = x ^ sub
        trial = row.travel(u, cut)
        if row.silent(x, u) and trial[0] == TARGET and len(trial[2]) < cost:
            faster.append(sub)
            if trial[2] == goal[2]:
                sufficient.append(sub)
        dest, after, trace = inhibited(row, x, cut, sub)
        if dest != TARGET or trace != first[2]:
            label = 'path'
        elif not row.silent(z, after):
            label = 'visible'
        else:
            changed = row.ordinary(after, 2 * p - 1)
            altered = row.travel(changed, cut)
            if changed == x:
                label = 'reset'
            elif altered[:1] == first[:1] and altered[2] == first[2]:
                label = 'old_path'
            else:
                label = compare(first, altered)
        frozen.append((sub, label))
        sub = (sub - 1) & diff
    smallest = min(s.bit_count() for s in sufficient)
    minimal = sorted(s for s in sufficient if s.bit_count() == smallest)
    revoked = []
    for s in minimal:
        other = y ^ s
        if not row.silent(x, other):
            revoked.append('visible')
        else:
            revoked.append(compare(first, row.travel(other, cut)))
    meta = (diff, initial, on_path, normal, endpoints)
    return meta, minimal, revoked, faster, frozen


def join(values):
    return ','.join(map(str, values)) or '-'


def main():
    totals = Counter()
    costs = Counter()
    evidence = []
    for n in range(3, 7):
        for r in range(64):
            row = Row(n, r)
            name = format(r, '06b')
            for e in row.experiments(Counter()):
                x, cut, p, base, cost, a, y, kind = e[:8]
                end, mu, lengths = repeated(row, e)
                totals[n, name, kind, end] += 1
                costs[kind, end, len(lengths), mu] += 1
                if kind != 'faster':
                    continue
                trial, wait, start = phases(row, e)
                meta, minimal, revoked, faster, frozen = intervene(row, e)
                evidence.append((n, name, x, cut, p, base, a, y, end, mu, join(lengths),
                                 join(trial), join(wait), start, *meta, join(minimal),
                                 join(revoked), join(sorted(faster)),
                                 join(f'{m}={v}' for m, v in sorted(frozen))))
    print('F n rule second end cases')
    for key, value in sorted(totals.items()):
        print('F', *key, value)
    print('D second end deliveries cycle_start cases')
    for key, value in sorted(costs.items()):
        print('D', *key, value)
    print('A n rule x cut p normal a y end cycle_start lengths phases waits wait_start '
          'diff first_diff visited baseline ends smallest revoke faster inhibit')
    for line in evidence:
        print('A', *line)


if __name__ == '__main__':
    main()
