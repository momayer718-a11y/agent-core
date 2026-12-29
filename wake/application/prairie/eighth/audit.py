"""Independent audit of the first three surveys. Read only, standard library."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import json


def check(condition, info):
    if not condition:
        raise ValueError(info)


def records(stem):
    for line in Path(__file__).with_name(stem + '.jsonl').read_text().splitlines():
        yield json.loads(line)


def compare(iterator, expected):
    actual = next(iterator, None)
    check(expected == actual, (expected, actual))


def graph(ps):
    # Generate from the sorted end by UNsorting adjacent increasing pairs.
    index = {p: i for i, p in enumerate(ps)}
    adj = [[] for _ in ps]
    for i, p in enumerate(ps):
        for edge in range(1, len(p)):
            if p[edge-1] < p[edge]:
                q = list(p)
                q[edge-1], q[edge] = q[edge], q[edge-1]
                adj[index[tuple(q)]].append((i, edge))
    return adj


def positions(p, colour, width):
    # Encode the full observation of all positions, most significant bit first.
    return int(''.join(colour[x-1] for x in p), 2)


def signals(states, mask, adj):
    seen = [(x & mask).bit_count() % 2 for x in states]
    sums = [{0}]
    for i in range(1, len(states)):
        sums.append({k + (seen[i] != seen[j]) for j, edge in adj[i] for k in sums[j]})
    return sums


def pack(values):
    return sum(1 << d for d in values)


def text(p):
    return ''.join(map(str, p))


def observed_joins(ps, adj, colour):
    # See which triples actually occur in descendants rather than inferring
    # locations from counts of mandatory predecessors and successors.
    joins = []
    for p, out in zip(ps, adj):
        r = {i for i in range(len(p)-2) if p[i] > p[i+1] > p[i+2]
             and colour[p[i]-1] == colour[p[i+2]-1] != colour[p[i+1]-1]}
        for t, edge in out:
            r.update(joins[t])
        joins.append(r)
    return joins


def contributions(p, colour, links):
    # Remove maxima first. The original survey moved minima first.
    q = list(p)
    w = [0]*(len(q)-1)
    while len(q) > 1:
        i = q.index(len(q))
        for j in range(i, len(q)-1):
            w[j] += colour[q[j+1]-1] != colour[len(q)-1]
        q.pop(i)
    for i in sorted(links, reverse=True):
        w[i] += w.pop(i+1)
    return w


def grouped(p, colour, links):
    w = contributions(p, colour, links)
    out = {0}
    for x in w:
        out = out.union(t+x for t in out)
    return out


def passive(ps, adj, colour, ref, sums_by_survey):
    n = len(colour)
    states = [positions(p, colour, n) for p in ps]
    joins = observed_joins(ps, adj, colour)
    fixed_values = [{0} for p in ps]
    single = {}
    for number in range(1, 2**(n-1)):
        mask = format(number, '0%db' % n)
        steps = signals(states, number, adj)
        fixed = strong = 0
        for k, options in enumerate(steps):
            # Equal adjacent edge flags iff the two outer mask bits agree.
            expected = all(mask[i] == mask[i+2] for i in joins[k])
            check(expected == (len(options) == 1), (ps[k], colour, mask))
            check(options == set(range(min(options), max(options)+1, 2)), options)
            if expected:
                fixed += 1
                strong += min(options) > 1
                fixed_values[k].update(options)
        reverse = pack(steps[-1])
        if '10' in colour:
            check((len(steps[-1]) == 1) == ('00' not in mask and '11' not in mask), mask)
        row = dict(n=n, colour=colour, mask=mask, total=len(ps), fixed=fixed,
                   strong=strong, reverse=reverse, errors=0, parity_gaps=0, first=None)
        compare(ref['masks'], row)
        sums_by_survey['masks'].update(total=len(ps), fixed=fixed, strong=strong)
        if mask.count('1') == 1:
            single[mask.index('1')+1] = steps
        if mask.count('0') == 1:
            single[1] = steps
    holes = 0
    first = None
    for k, options in enumerate(fixed_values):
        check(options == grouped(ps[k], colour, joins[k]), (ps[k], colour, options))
        if len(options) <= max(options):
            holes += 1
            if first is None:
                first = [text(ps[k]), pack(options), contributions(ps[k], colour, joins[k])]
    compare(ref['masks'], dict(n=n, colour=colour, pairs=len(ps), holes=holes,
                               first_hole=first, misses=0, first_miss=None))
    sums_by_survey['masks'].update(pairs=len(ps), holes=holes)
    for site in range(1, n+1):
        opts = single[site]
        # Follow the first d changes, wait out the remaining even number.
        cut = [pack(range(max(o) % 2, max(o)+1, 2)) for o in opts]
        row = dict(n=n, colour=colour, site=site, single='10' not in colour,
                   locked=list(map(pack, opts)), cut=cut, total=len(ps),
                   fixed=sum(len(o) == 1 for o in opts),
                   strong=sum(len(o) == 1 and min(o) >= 2 for o in opts),
                   gaps=sum(len(o) > 1 for o in opts), parity_gaps=0,
                   reverse_strong=int(len(opts[-1]) == 1 and min(opts[-1]) >= 2))
        compare(ref['contact'], row)
        sums_by_survey['contact'].update({k: row[k] for k in
                                         ['total', 'fixed', 'strong', 'gaps']})
    return single, fixed_values


def forward(adj, reading, pivot, left):
    # A bit denotes an INITIAL permutation. Group histories by the current
    # arrangement, position of the wall (short or long left part) and dose.
    visiting = [[{}, {}] for _ in adj]
    done, stuck = {}, 0
    for i in reversed(range(len(adj))):
        target = int(reading[i] != left)
        at = visiting[i]
        at[target][0] = at[target].get(0, 0) | 1 << i
        for long in [1-target, target]:
            onward = [q for q, edge in adj[i] if edge != pivot-1+long]
            for d, start in at[long].items():
                if long != target:
                    at[target][d+1] = at[target].get(d+1, 0) | start
                elif not onward:
                    if i == 0:
                        done[d] = done.get(d, 0) | start
                    else:
                        stuck |= start
                for q in onward:
                    a = visiting[q][long]
                    a[d] = a.get(d, 0) | start
        visiting[i] = None
    return done, stuck


def rods(ps, adj, colour, by_site, guarantees, ref, counts):
    n = len(colour)
    full = [all(set(p[:i]) != set(range(1, i+1)) for i in range(1, n)) for p in ps]
    for s in range(1, n+1):
        r = [int(colour[p[s-1]-1]) for p in ps]
        for j in range(2, n):
            for b in (0, 1):
                done, stuck = forward(adj, r, j, b)
                row = dict(n=n, colour=colour, s=s, j=j, b=b, total=len(ps),
                           jam=stuck.bit_count(), jam_only=0, multi=0,
                           A=0, B=0, C=0, through_B=0, max_B=0, max_C=0)
                for k, p in enumerate(ps):
                    finished = {d for d, starts in done.items() if starts >> k & 1}
                    jammed = bool(stuck >> k & 1)
                    check(finished or jammed, (p, s, j, b))
                    row['jam_only'] += not finished
                    row['multi'] += len(finished) > 1
                    if jammed or len(finished) != 1 or min(finished) <= 1:
                        continue
                    d = min(finished)
                    plain = by_site[s][k]
                    entry = [text(p), d, pack(plain), pack(guarantees[k])]
                    row['A'] += 1
                    row.setdefault('first_A', entry)
                    if plain == finished:
                        continue
                    row['B'] += 1
                    row['through_B'] += full[k]
                    row['max_B'] = max(row['max_B'], d)
                    row.setdefault('first_B', entry)
                    if d not in guarantees[k]:
                        row['C'] += 1
                        row['max_C'] = max(row['max_C'], d)
                        row.setdefault('first_C', entry)
                compare(ref, row)
                counts.update({k: row[k] for k in 'total jam jam_only multi A B C through_B'.split()})


def audit():
    data = {k: records(k) for k in ['contact', 'masks', 'rod']}
    counts = {k: Counter() for k in data}
    for n in range(2, 7):
        ps = list(permutations(range(1, n+1)))
        adj = graph(ps)
        for m in range(1, 2**(n-1)):
            colour = format(m, '0%db' % n)
            single, values = passive(ps, adj, colour, data, counts)
            rods(ps, adj, colour, single, values, data['rod'], counts['rod'])
    for k, it in data.items():
        check(next(it, None) is None, k)
        print(k, dict(counts[k]))
    check(counts['contact']['total'] == 143650 and counts['masks']['total'] == 720152
          and counts['rod']['total'] == 1128156, counts)


if __name__ == '__main__':
    audit()
