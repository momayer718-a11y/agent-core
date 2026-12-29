"""Exhaustive search by following the sole possible advancing head."""
from collections import defaultdict
from itertools import combinations_with_replacement, product


def digits(seq):
    return ''.join(map(str, seq))


def words(q, n):
    for tail in product(range(q), repeat=n-1):
        yield (0, *tail)


def frame(w, q):
    return tuple((a - w[0]) % q for a in w)


def canon(w, q):
    return min(frame(v[i:] + v[:i], q) for v in (w, w[::-1])
               for i in range(len(w)))


def contexts(q):
    return {pair: j for j, pair in enumerate(combinations_with_replacement(range(q), 2))}


def tests(w, q, index):
    return tuple(index[tuple(sorted(((w[i-1]-x) % q, (w[(i+1) % len(w)]-x) % q)))]
                 for i, x in enumerate(w))


def orbit_patterns(q, n):
    """Start at site zero. Advance the coordinate frame after each change."""
    index = contexts(q)
    moves = {}
    for w in words(q, n):
        scan = tests(w, q, index)
        if scan[0] not in scan[1:]:
            moves[w] = scan[0], set(scan[1:]), {v: frame(w[1:]+(v,), q) for v in range(1, q)}
    cycles = defaultdict(set)
    for root in moves:
        stack = [(root, (), (-1,)*len(index))]
        while stack:
            w, path, table = stack.pop()
            if path and w == root:
                cycles[table].update(path)
                continue
            if w < root or w in path or w not in moves:
                continue
            head, rest, choices = moves[w]
            if table[head] == 0 or any(table[i] > 0 for i in rest):
                continue
            base = list(table)
            for i in rest:
                base[i] = 0
            for v, z in choices.items():
                if table[head] in (-1, v):
                    base[head] = v
                    stack.append((z, path + (w,), tuple(base)))
    return cycles


def expand(pattern, q):
    domains = [range(q) if a < 0 else (a,) for a in pattern]
    return product(*domains)


class Ring:
    """A vertex here includes rotations, reflections and uniform shifts."""
    def __init__(self, q, n):
        self.q, self.n = q, n
        self.index = contexts(q)
        self.reps = sorted({canon(w, q) for w in words(q, n)})
        self.rank = {w:i for i, w in enumerate(self.reps)}
        self.transitions = []
        self.static = {}
        for i, w in enumerate(self.reps):
            scan = tests(w, q, self.index)
            mask = sum(1 << x for x in set(scan))
            self.static.setdefault(mask, i)
            arcs = []
            for j, test in enumerate(scan):
                dest = [i]
                for v in range(1, q):
                    z = w[:j] + ((w[j]+v) % q,) + w[j+1:]
                    dest.append(self.rank[canon(z, q)])
                arcs.append((test, dest))
            self.transitions.append(arcs)

    def rule_cycles(self):
        targets = defaultdict(set)
        patterns = orbit_patterns(self.q, self.n)
        for pattern, members in patterns.items():
            sinks = {self.rank[canon(z, self.q)] for z in members}
            for rule in expand(pattern, self.q):
                targets[rule].update(sinks)
        return targets

    def classify(self, rule, sinks):
        mask = sum(1 << j for j, x in enumerate(rule) if not x)
        for condition, i in self.static.items():
            if condition & mask == condition:
                return 2, i, 0
        edges = [[] for _ in self.reps]
        for src, choices in enumerate(self.transitions):
            for test, dest in choices:
                if rule[test]:
                    edges[dest[rule[test]]].append(src)
        queue = list(sinks)
        seen = set(sinks)
        for i in queue:
            for prev in edges[i]:
                if prev not in seen:
                    queue.append(prev)
                    seen.add(prev)
        if len(seen) < len(edges):
            bad = set(range(len(edges)))-seen
            return 3, min(bad), len(bad)
        return 4, None, 0


def serial(rule, q):
    j = 0
    for a in rule:
        j = j*q+a
    return j


def search(q, n):
    ring = Ring(q, n)
    locks = ring.rule_cycles()
    labels = bytearray([1]) * (q**len(ring.index))
    examples = {1: ('0'*len(ring.index), '', '0'*n, '')}
    passed = set()
    for rule in sorted(locks):
        targets = locks[rule]
        category, bad, size = ring.classify(rule, targets)
        labels[serial(rule, q)] = category
        if category not in examples:
            examples[category] = (digits(rule), digits(ring.reps[min(targets)]),
                                  '' if bad is None else digits(ring.reps[bad]), size or '')
        if category == 4:
            passed.add(rule)
    return labels, passed, examples


def experiment():
    out = {'classes': ['q,n,all,no_sweep,fixed,other_trap,success'],
           'joint': ['q,class5,class7,rules'],
           'examples': ['q,n,category,rule,sweep,blocked,unreachable_orbits'],
           'passed': ['q,rule,n5,n7']}
    for q in (2, 3, 4):
        results = {}
        for n in (5, 7):
            labels, passed, examples = results[n] = search(q, n)
            counts = [labels.count(i) for i in range(1, 5)]
            if sum(counts) != len(labels):
                raise ValueError('partition')
            out['classes'].append(','.join(map(str, (q,n,len(labels),*counts))))
            for category, sample in sorted(examples.items()):
                out['examples'].append(','.join(map(str, (q,n,category,*sample))))
        table = [[0]*5 for _ in range(5)]
        for a, b in zip(results[5][0], results[7][0], strict=True):
            table[a][b] += 1
        for i, j in product(range(1, 5), repeat=2):
            out['joint'].append(f'{q},{i},{j},{table[i][j]}')
        for r in sorted(results[5][1] | results[7][1]):
            out['passed'].append(f'{q},{digits(r)},{int(r in results[5][1])},{int(r in results[7][1])}')
    return out


if __name__ == '__main__':
    from pathlib import Path
    for name, rows in experiment().items():
        Path(name + '.csv').write_text('\n'.join(rows)+'\n')
