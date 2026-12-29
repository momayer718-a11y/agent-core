"""Finite forest model. Edge 01 is bit zero. Day one starts after the miss."""
from functools import cache
from itertools import combinations, product


def csv_text(header, rows):
    return header+'\n'+''.join(','.join(map(str, row))+'\n' for row in rows)


def bits(x):
    while x:
        low = x & -x
        yield low
        x ^= low


class Sand:
    def __init__(self, n):
        self.n = n
        self.edge = {1 << i: e for i, e in enumerate(combinations(range(n), 2))}
        self.bit = {e: i for i, e in self.edge.items()}
        self.jobs = tuple(self.edge)[1:]
        self.paths = {}
        self.connected = {}

    def show(self, word):
        return ' '.join(str(i)+str(j) for i, j in map(self.edge.get, word))

    def prepare(self, graph):
        if graph in self.paths:
            return
        adj = [[] for _ in range(self.n)]
        for b in bits(graph):
            i, j = self.edge[b]
            adj[i].append((j, b))
            adj[j].append((i, b))
        choices = dict(zip(self.edge, self.edge))
        self.connected[graph] = False
        for source in range(self.n-1):
            todo = [(source, -1, 0)]
            seen = set()
            while todo:
                x, parent, used = todo.pop()
                assert x not in seen
                seen.add(x)
                if x > source:
                    pair = self.bit[source, x]
                    choices[pair] = used
                    if pair == 1:
                        self.connected[graph] = True
                for y, b in adj[x]:
                    if y != parent:
                        todo.append((y, x, used | b))
        self.paths[graph] = choices

    def route(self, graph, pair):
        self.prepare(graph)
        return self.paths[graph][pair]

    def linked(self, graph):
        self.prepare(graph)
        return self.connected[graph]

    def history(self, word):
        # 01 was last used on -(m+1). All older marks have disappeared.
        graph = 1
        expiry = []
        for pair in word:
            used = self.route(graph, pair)
            expiry = [g & ~used for g in expiry]+[used]
            graph |= used
        # Old unrenewed 01 drops out at the end of day zero.
        return tuple(expiry)

    def replay(self, expiry, future, punctual=False):
        assert len(expiry) == len(future)
        fresh = int(punctual)
        graph = fresh | sum(expiry)
        rows = []
        for due, pair in zip(expiry, future):
            used = self.route(graph, pair)
            fresh |= used
            graph = (graph & ~due) | fresh
            rows.append((pair, used, graph))
        assert graph == fresh
        return rows

    def permute(self, expiry, perm):
        mapping = {b: self.bit[tuple(sorted((perm[i], perm[j])))]
                   for b, (i, j) in self.edge.items()}
        return tuple(sum(mapping[b] for b in bits(g)) for g in expiry)


def cell(n, m):
    s = Sand(n)
    words = list(product(s.jobs, repeat=m))
    width = len(words)
    full = (1 << width)-1
    touches = [0, 0, 0]
    for index, word in enumerate(words):
        names = {v for b in word for v in s.edge[b] if v < 2}
        touches[len(names)] |= 1 << index

    @cache
    def outcomes(expiry, fresh):
        # For a fixed past, each output integer has one bit per future word.
        # The last output tests the final graph after hiding 01.
        graph = fresh | sum(expiry)
        s.prepare(graph)
        after = sum(expiry[1:])
        size = len(expiry)
        block = len(s.jobs)**(size-1)
        unit = (1 << block)-1
        result = [0]*(size+1)
        for i, pair in enumerate(s.jobs):
            new = fresh | s.paths[graph][pair]
            shift = i*block
            if s.linked(new | after):
                result[0] |= unit << shift
            if size == 1:
                if s.linked(new & ~1):
                    result[1] |= 1 << shift
            else:
                for j, field in enumerate(outcomes(expiry[1:], new), 1):
                    result[j] |= field << shift
        return tuple(result)

    blind = outcomes((0,)*m, 0)[-1]
    perm = [0, 1]+list(range(3, n))+[2]
    counts = dict.fromkeys(('unbroken', 'gap', 'ever', 'relapse', 'restored',
                            'also_punctual', 'also_cleared', 'only_cleared',
                            'strict', 'touch0', 'touch1', 'touch2',
                            'keep_only', 'shift_only', 'both', 'neither'), 0)
    first = {}
    for past in words:
        expiry = s.history(past)
        kept = outcomes(expiry, 0)
        punctual = outcomes(expiry, 1)
        assert not punctual[-1]  # every punctual final forest contains 01
        if s.linked(sum(expiry)):
            counts['unbroken'] += width
            first.setdefault('unbroken', (past, words[0]))
            continue
        assert kept[-1] == kept[-2]
        ever = 0
        for seen in kept[:-1]:
            ever |= seen
        final = kept[-1]
        strict = final & ~blind & ~punctual[-1]
        shifted = outcomes(s.permute(expiry, perm), 0)[-1]
        masks = {
            'gap': full, 'ever': ever, 'relapse': ever & ~final, 'restored': final,
            'also_punctual': final & punctual[-1], 'also_cleared': final & blind,
            'only_cleared': blind & ~final, 'strict': strict,
            'touch0': strict & touches[0], 'touch1': strict & touches[1],
            'touch2': strict & touches[2], 'keep_only': final & ~shifted,
            'shift_only': shifted & ~final, 'both': final & shifted,
            'neither': full & ~(final | shifted)
        }
        for tag, mask in masks.items():
            counts[tag] += mask.bit_count()
            if mask and tag not in first:
                first[tag] = (past, words[(mask & -mask).bit_length()-1])
    assert counts['unbroken'] + counts['gap'] == width**2
    assert counts['ever'] == counts['restored'] + counts['relapse']
    assert counts['strict'] == sum(counts[f'touch{i}'] for i in range(3))
    assert counts['keep_only'] == counts['shift_only']
    outcomes.cache_clear()
    return counts, [(k, s.show(a), s.show(b)) for k, (a, b) in sorted(first.items())]


def census():
    rows, examples = [], []
    for n in (4, 5, 6):
        for m in (1, 2, 3):
            hist, cases = cell(n, m)
            total = (n*(n-1)//2-1)**(2*m)
            rows.append((n, m, total, *hist.values()))
            examples.extend((n, m, *r) for r in cases)
    return {'census.csv': csv_text('n,m,total,'+','.join(hist), rows),
            'first.csv': csv_text('n,m,event,past,future', examples)}


if __name__ == '__main__':
    for content in census().values():
        print(content, end='')
