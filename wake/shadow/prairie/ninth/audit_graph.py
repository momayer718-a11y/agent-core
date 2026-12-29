"""Independent audit using oriented differences and sets of rules as integers.

The search does not import any of the experimental programs. It neither fills
partial tables along paths nor identifies a word with its mirror image.
"""
from array import array
from collections import Counter
from csv import DictReader
from itertools import product


def need(condition, what):
    if not condition:
        raise ValueError(what)


def text(seq):
    return ''.join(str(x) for x in seq)


def radix(i, q, width):
    w = []
    for _ in range(width):
        i, d = divmod(i, q)
        w.append(d)
    return ''.join(map(str, reversed(w)))


def slot(a, b, q):
    """Index seen between an incoming difference a and outgoing difference b."""
    i, j = sorted(((-a) % q, b))
    return i*q - i*(i-1)//2 + j-i


def positions(bits):
    for k, v in enumerate(bits.to_bytes((bits.bit_length()+7)//8, 'little')):
        while v:
            low = v & -v
            yield 8*k + low.bit_length()-1
            v -= low


def masks(q, names=None):
    w = q*(q+1)//2
    if names is not None:
        size = len(names)
        rows = []
        for column in zip(*names, strict=True):
            row = [0]*q
            for i, x in enumerate(column):
                row[int(x)] |= 1 << i
            rows.append(row)
    else:
        # Every base-q table number is represented by its own bit.
        size = q**w
        all_bits = (1 << size)-1
        rows = []
        for j in range(w):
            run = q**(w-j-1)
            one = ((1 << run)-1) * (all_bits // ((1 << (q*run))-1))
            rows.append([one << (d*run) for d in range(q)])
    return (1 << size)-1, rows


def wheel(q, n, family):
    """Keep all nodes with arbitrarily long directed prehistories.

    In the moving frame a node has at most one successor for each rule.
    Thus the fixed point contains cycles only. Mirroring handles reverse sweeps.
    """
    whole, tests = family
    pair = {(a,b):slot(a,b,q) for a in range(q) for b in range(q)}
    cache = {}
    # For long rings the cohort has few distinct sets of disabled entries.
    candidates = {}
    for seq in product(range(q), repeat=n-1):
        w = seq+((-sum(seq)) % q,)
        first = pair[w[:2]]
        rest = frozenset(pair[k] for k in zip(w[1:], w[2:]+w[:1]))
        if first in rest:
            continue
        # On the long rings eliminate words lacking even local compatibility.
        if n > 7:
            key = first, rest
            if key not in cache:
                possible = whole ^ tests[first][0]
                for h in rest:
                    possible &= tests[h][0]
                cache[key] = possible
            if not cache[key]:
                continue
        candidates[w] = (first, rest)
    arrows = {}
    for w, (head, rest) in candidates.items():
        for d in range(1, q):
            v = ((w[1]-d) % q,) + w[2:] + ((w[0]+d) % q,)
            if v in candidates:
                key, other = candidates[v]
                if key not in rest and head not in other:
                    arrows.setdefault(w, []).append((v, d))
    # First drop all noncyclic fringe without using any rule digits.
    while True:
        incoming = {v for fan in arrows.values() for v, _ in fan}
        fewer = {w: [(v,d) for v,d in fan if v in arrows]
                 for w, fan in arrows.items()
                 if w in incoming and any(v in arrows for v,_ in fan)}
        if len(fewer) == len(arrows):
            break
        arrows = fewer
    active = {}
    for w in arrows:
        h, rest = candidates[w]
        possible = whole ^ tests[h][0]
        for j in rest:
            possible &= tests[j][0]
        active[w] = possible
    while True:
        smaller = {w:0 for w in arrows}
        for w, fan in arrows.items():
            for v, d in fan:
                if v in active:
                    smaller[v] |= active[w] & tests[candidates[w][0]][d] & active[v]
        if active == smaller:
            return {w:x for w,x in active.items() if x}
        active = smaller


def code(w, q):
    k = 0
    for x in w:
        k = k*q+x
    return k


def mirror(w, q):
    return tuple((-x) % q for x in reversed(w))


class Necklaces:
    def __init__(self, q, n):
        self.q, self.n = q, n
        self.rank = array('i', [-1])*(q**n)
        self.reps = []
        base = q**(n-1)
        for k, seq in enumerate(product(range(q), repeat=n-1)):
            last = (-sum(seq)) % q
            j = k*q+last
            if self.rank[j] != -1:
                continue
            for _ in range(n):
                self.rank[j] = len(self.reps)
                j = q*(j % base) + j//base
            self.reps.append(seq+(last,))

    def index(self, w):
        return self.rank[code(w, self.q)]

    def difference(self, colors):
        return tuple((y-x) % self.q for x,y in zip(colors, colors[1:]+colors[:1]))

    def reach(self, names, targets):
        """Many-rule reverse BFS. Edges are obtained by undoing each possible update."""
        q, n = self.q, self.n
        total, filters = masks(q, names)
        slots = {(a,b):slot(a,b,q) for a in range(q) for b in range(q)}
        conditions, ids = [], {}
        for row in filters:
            for value in row[1:]:
                if value and value not in ids:
                    ids[value] = len(conditions)
                    conditions.append(value)
        shift = len(conditions).bit_length()
        low = (1 << shift)-1
        reverse = []
        fixed = 0
        powers = [q**i for i in reversed(range(n))]
        for w in self.reps:
            number = code(w, q)
            edges = []
            still = total
            for j, y in enumerate(w):
                x = w[j-1]
                still &= filters[slots[x, y]][0]
                for delta in range(1, q):
                    a, b = (x-delta) % q, (y+delta) % q
                    subset = filters[slots[a,b]][delta]
                    if subset:
                        original = number+(a-x)*powers[j-1]+(b-y)*powers[j]
                        prev = self.rank[original]
                        if prev < 0:
                            raise ValueError('invalid edge sum')
                        edges.append((prev << shift) | ids[subset])
            fixed |= still
            reverse.append(array('I', edges))
        seen = [0]*len(self.reps)
        for w, allowed in targets.items():
            for x in (w, mirror(w, q)):
                seen[self.index(x)] |= allowed
        front = {i: v for i, v in enumerate(seen) if v}
        reached_all = 0
        depths = {}
        t = 0
        while front:
            complete = total
            for bits in seen:
                complete &= bits
                if not complete:
                    break
            for r in positions(complete ^ reached_all):
                depths[r] = t
            reached_all = complete
            later = {}
            for vertex, fresh in front.items():
                for edge in reverse[vertex]:
                    parent = edge >> shift
                    add = (fresh & conditions[edge & low]) & ~seen[parent]
                    if add:
                        seen[parent] |= add
                        later[parent] = later.get(parent, 0) | add
            front = later
            t += 1
        need(not (fixed & reached_all), 'fixed and globally successful')
        return fixed, depths, seen


def check_examples(graph, rows, categories, names, seen, cycles):
    q, n = graph.q, graph.n
    size = q*(q+1)//2
    for row in rows:
        kind = int(row['category'])
        name = row['rule']
        need(name == radix(categories.index(kind), q, size), 'representative')
        if kind == 1:
            need(not row['sweep'] and name == '0'*size, 'no sweep witness')
            continue
        j = names.index(name)
        lock = graph.difference(tuple(map(int, row['sweep'])))
        need(any((bits >> j) & 1 and graph.index(lock) in
                 (graph.index(w), graph.index(mirror(w,q))) for w,bits in cycles.items()),
             'missing sweep')
        if kind == 4:
            need(not row['blocked'], 'spurious block')
            continue
        word = graph.difference(tuple(map(int, row['blocked'])))
        if kind == 2:
            need(all(name[slot(word[i-1], word[i], q)] == '0' for i in range(n)), 'fixed')
        if kind == 3:
            need(not (seen[graph.index(word)] >> j) & 1, 'claimed trap escapes')
            ids = {min(i, graph.index(mirror(w,q))) for i,w in enumerate(graph.reps)
                   if not (seen[i] >> j) & 1}
            need(len(ids)==int(row['unreachable_orbits']), 'trap orbit count')


def verify(data):
    summaries = list(DictReader(data['classes']))
    examples = list(DictReader(data['examples']))
    joint = list(DictReader(data['joint']))
    successes = []
    for q in (2, 3, 4):
        cols = q*(q+1)//2
        universe = q**cols
        tests = masks(q)
        pair = []
        for n in (5, 7):
            categories = bytearray([1])*universe
            cycles = wheel(q, n, tests)
            some = 0
            for allowed in cycles.values():
                some |= allowed
            indices = list(positions(some))
            graph = Necklaces(q,n)
            names = [radix(i,q,cols) for i in indices]
            small = {}
            reached = []
            if names:
                for w, bits in cycles.items():
                    flags = bytearray((len(names)+7)//8)
                    payload = bits.to_bytes((universe+7)//8, 'little')
                    for i, j in enumerate(indices):
                        if payload[j//8] & (1 << (j%8)):
                            flags[i//8] |= 1 << (i%8)
                    small[w] = int.from_bytes(flags,'little')
                frozen, maximum, reached = graph.reach(names, small)
                for i, j in enumerate(indices):
                    categories[j] = 2 if frozen & (1 << i) else (4 if i in maximum else 3)
            key = (str(q),str(n))
            sample = [r for r in examples if (r['q'],r['n'])==key]
            need(set(int(r['category']) for r in sample) == set(categories), 'example classes')
            check_examples(graph,sample,categories,names,reached,small)
            summary = list(summaries.pop(0).values())
            expected = [q,n,universe]+[categories.count(i) for i in range(1,5)]
            need(list(map(int,summary))==expected, 'class counts')
            pair.append(categories)
        counts = Counter(zip(*pair, strict=True))
        for a,b in product(range(1,5),repeat=2):
            need(list(map(int,joint.pop(0).values())) == [q,a,b,counts[a,b]], 'joint cells')
        for i,(a,b) in enumerate(zip(*pair,strict=True)):
            if 4 in (a,b):
                successes.append(f'{q},{radix(i,q,cols)},{int(a==4)},{int(b==4)}')
        print('All classifications and joint cells agree for',q,'colors.',flush=True)
        del tests
    need(not summaries and not joint and successes==data['passed'][1:], 'success list')
    names = [line.split(',')[1] for line in successes if line.endswith(',1,1')]
    by_size = list(DictReader(data['sizes']))
    for n in (5,7,9,11):
        graph = Necklaces(4,n)
        cycles = wheel(4, n, masks(4,names))
        need(all(max(w.count(1),w.count(3))==n-1 for w in cycles), 'unexpected wave type')
        frozen, depths, _ = graph.reach(names, cycles)
        need(not frozen and len(depths)==288, 'unexpected size failure')
        for j, name in enumerate(names):
            need(list(by_size.pop(0).values())==[str(n),name,'0',str(depths[j]),''],
                 'shortest distance')
        print('Distances agree at length',n,'on',len(graph.reps),'oriented necklaces.',flush=True)
    need(not by_size, 'extra distance row')
