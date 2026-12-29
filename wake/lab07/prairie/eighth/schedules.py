"""One common infinite price sequence from several possible starting phases."""
from csv import DictReader
from itertools import combinations
from delay import ROOT, quote, step, updates, history, INF
from diamond import tsv

LIMIT = 300000


def cohort():
    with (ROOT/'delay.tsv').open() as f:
        for i, e in enumerate(DictReader(f, delimiter='\t'), 1):
            if e['first'] == '-1':
                H, q, u, v = (int(e[k]) for k in ('H', 'q', 'u6', 'v6'))
                start = tuple(map(int, e['start'].split(',')))
                yield i, H, q, u, v, start


def vary(H, q, u, v, start, yesterday=None):
    """Yesterday's thickness if supplied, else the one-bit rule."""
    plus, minus = updates(H, q)
    h = start
    seen, moves = {}, []
    while h[4] and (h, yesterday) not in seen:
        seen[h, yesterday] = len(moves)
        skip, take, D, _ = quote(h, u, v)
        charge = yesterday if yesterday is not None else (1 if h[4] == 1 else H)
        route = take if D > 6*charge else skip
        moves.append(route)
        if yesterday is not None:
            yesterday = h[4]
        h = step(h, route, plus, minus)
    return ''.join(moves), seen.get((h, yesterday), -1), all(h)


class Search:
    def __init__(self, H, q, u, v, full):
        self.plus, self.minus = updates(H, q)
        self.u, self.v, self.full = u, v, full
        self.nexts, self.chosen, self.failed = {}, {}, {}
        self.expanded = 0

    def choices(self, h):
        if h not in self.nexts:
            avoid, take, D, _ = quote(h, self.u, self.v)
            self.nexts[h] = (D, step(h, take, self.plus, self.minus),
                             step(h, avoid, self.plus, self.minus))
        return self.nexts[h]

    def successors(self, block):
        cuts = [self.choices(h) for h in block]
        prices = {0}
        prices.update(d for d, _, _ in cuts if 0 < d < INF)
        for k in sorted(prices):
            nxt = {yes if d > k else no for d, yes, no in cuts}
            if all(all(h) if self.full else h[4] for h in nxt):
                yield k, tuple(sorted(nxt))

    def prove(self, root):
        """DFS with shared solved subgraphs. A back edge proves a lasso.
        Failed nodes store exact longest jointly safe prefix length."""
        if root in self.failed or root in self.chosen:
            return
        stack, path = [], set()

        def enter(z):
            self.expanded += 1
            path.add(z)
            stack.append([z, iter(self.successors(z)), 0, None])

        if self.expanded >= LIMIT:
            return
        enter(root)
        while stack:
            z, outgoing, length, _ = stack[-1]
            edge = next(outgoing, None)
            if edge is None:
                self.failed[z] = length
                path.remove(z)
                stack.pop()
                if stack:
                    stack[-1][2] = max(stack[-1][2], length+1)
                continue
            k, y = edge
            if y in self.failed:
                stack[-1][2] = max(length, 1+self.failed[y])
                continue
            stack[-1][3] = edge
            if y in path or y in self.chosen:
                for node, _, _, successor in stack:
                    self.chosen[node] = successor
                return
            if self.expanded >= LIMIT:
                return
            enter(y)

    def answer(self, starts):
        root = tuple(sorted(set(starts)))
        self.prove(root)
        if root in self.failed:
            return 'no', self.failed[root], '-'
        if root not in self.chosen:
            return 'cut', -1, '?'
        z, seen, fees = root, {}, []
        while z not in seen:
            seen[z] = len(seen)
            k, z = self.chosen[z]
            fees.append(str(k))
        i = seen[z]
        return 'yes', -1, ','.join(fees[:i])+'|'+','.join(fees[i:])


def tables():
    rows, controls, size = [], [], []
    for case, H, q, u, v, start in cohort():
        states, word, gaps, mu, _ = history(H, q, u, v, start)
        loop = states[mu:]
        bw, bm, full = vary(H, q, u, v, start)
        bit = bw[:bm]+'|'+bw[bm:] if bm >= 0 else bw+'!'
        for p, h in enumerate(loop):
            # A known-phase schedule can play the original fees indefinitely.
            for j in range(len(loop)):
                i = (p+j) % len(loop)
                y = loop[i]
                a, b, D, _ = quote(y, u, v)
                assert step(y, b if D > 6*y[4] else a, *updates(H, q)) == loop[(i+1) % len(loop)]
            lag, m, kept = vary(H, q, u, v, h, loop[p-1][4])
            controls.append((case, p, bit, int((bw, bm) == (word, mu)), int(full),
                             lag[:m]+'|'+lag[m:] if m >= 0 else lag+'!', int(kept)))
        for target in ('x', 'five'):
            search = Search(H, q, u, v, target == 'five')
            rows.append((case, target, '*', *search.answer(loop)))
            for a, b in combinations(range(len(loop)), 2):
                rows.append((case, target, f'{a},{b}', *search.answer([loop[a], loop[b]])))
            size.append((case, target, len(loop), search.expanded, len(search.chosen),
                         len(search.failed)))
    return {'schedules.tsv': tsv('case target phases feasible safe prices6', rows),
            'sensors.tsv': tsv('case phase bit same bit5 lag lag5', controls),
            'search.tsv': tsv('case target period expanded positive negative', size)}


if __name__ == '__main__':
    for name, body in tables().items():
        print(name, body.count('\n')-1)
