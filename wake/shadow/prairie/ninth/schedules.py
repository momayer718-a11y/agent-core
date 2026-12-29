"""Length tests and an adversarial scheduler on the paired survivors."""
from array import array
from collections import deque
from itertools import product
from rings import contexts, digits, frame, tests


def word(j, n):
    return tuple((j >> (2*i)) & 3 for i in reversed(range(n)))


def number(w):
    j = 0
    for x in w:
        j = 4*j + x
    return j


def adjacent(w, idx):
    """Destinations retain the site identities. Only color shifts are removed."""
    for i, test in enumerate(tests(w, 4, idx)):
        dest = []
        for d in range(4):
            z = w[:i] + ((w[i]+d) % 4,) + w[i+1:]
            dest.append(number(frame(z, 4)))
        yield test, dest


class Board:
    def __init__(self, n):
        self.n = n
        self.idx = contexts(4)
        self.orbit = array('i', [-1]) * (4**(n-1))
        self.reps, self.mass = [], []
        for j in range(len(self.orbit)):
            if self.orbit[j] != -1:
                continue
            w = word(j, n)
            members = {number(frame(v[i:]+v[:i], 4))
                       for v in (w, w[::-1]) for i in range(n)}
            for t in members:
                self.orbit[t] = len(self.reps)
            self.reps.append(w)
            self.mass.append(4*len(members))
        if sum(self.mass) != 4**n:
            raise ValueError('orbit sizes')
        self.arcs = [[(test, tuple(self.orbit[i] for i in dest))
                      for test, dest in adjacent(w, self.idx)] for w in self.reps]
        if n <= 7:
            self.named = [list(adjacent(word(j, n), self.idx)) for j in range(len(self.orbit))]

    def advances(self, w, rule, length):
        # Lift the quotient cycle. Two extra steps check both sides of the seam.
        direction = None
        for t in range(length+2):
            [i] = [j for j, test in enumerate(tests(w, 4, self.idx)) if rule[test]]
            if t:
                step = (i - prev) % self.n
                if step not in (1, self.n-1) or direction not in (None, step):
                    return False
                direction = step
            d = rule[tests(w, 4, self.idx)[i]]
            w = w[:i] + ((w[i]+d) % 4,) + w[i+1:]
            prev = i
        return True

    def random_result(self, rule):
        back = [[] for _ in self.reps]
        solo = {}
        for i, row in enumerate(self.arcs):
            enabled = 0
            for t, dest in row:
                if rule[t]:
                    j = dest[rule[t]]
                    back[j].append(i)
                    enabled += 1
            if enabled == 1:
                solo[i] = j
        targets = set()
        while solo:
            i = next(iter(solo))
            path, position = [], {}
            while i in solo:
                position[i] = len(path)
                path.append(i)
                i = solo.pop(i)
            if i in position:
                cycle = path[position[i]:]
                if self.advances(self.reps[i], rule, len(cycle)):
                    targets.update(cycle)
        if not targets:
            raise ValueError('paired rule lost all sweeps')
        dist = [-1]*len(back)
        queue = list(targets)
        for i in queue:
            dist[i] = 0
        for i in queue:
            for j in back[i]:
                if dist[j] == -1:
                    dist[j] = dist[i]+1
                    queue.append(j)
        bad = sum(size for size, d in zip(self.mass, dist) if d < 0)
        blocked = digits(self.reps[dist.index(-1)]) if bad else ''
        return targets, (bad, max(dist), blocked)


def components(graph, back, live):
    """Kosaraju, keeping loops and distinct labels on the same arc."""
    seen = set()
    finish = []
    for start in live:
        if start in seen:
            continue
        stack = [start]
        while stack:
            j = stack.pop()
            if j < 0:
                finish.append(~j)
            elif j not in seen:
                seen.add(j)
                stack.append(~j)
                stack.extend(i for i in graph[j] if i in live and i not in seen)
    seen.clear()
    for j in reversed(finish):
        if j not in seen:
            seen.add(j)
            block = [j]
            for x in block:
                for i in back[x]:
                    if i not in seen:
                        seen.add(i)
                        block.append(i)
            yield set(block)


def path(graph, start, dest, allowed):
    queue = deque([start])
    pref = {start:''}
    while queue:
        i = queue.popleft()
        if i == dest:
            return pref[i]
        for k, j in enumerate(graph[i]):
            if j in allowed and j not in pref:
                queue.append(j)
                pref[j] = pref[i]+str(k)
    raise ValueError('path absent')


def cycle(graph, block, n):
    # Connect one edge per scheduling label in this strong component.
    at = start = min(block)
    seq = ''
    for label in range(n):
        via = min(i for i in block if graph[i][label] in block)
        seq += path(graph, at, via, block)+str(label)
        at = graph[via][label]
    return seq + path(graph, at, start, block)


def fair_result(b, rule, targets):
    graph = [tuple(dest[rule[t]] for t, dest in row) for row in b.named]
    live = {i for i, orbit in enumerate(b.orbit) if orbit not in targets}
    back = [[] for _ in graph]
    for i in live:
        for j in graph[i]:
            if j in live:
                back[j].append(i)
    troubled = set()
    sample = None
    for block in components(graph, back, live):
        if not all(any(graph[i][j] in block for i in block) for j in range(b.n)):
            continue
        basin = set(block)
        queue = list(block)
        for i in queue:
            for j in back[i]:
                if j not in basin:
                    basin.add(j)
                    queue.append(j)
        key = (0 not in basin, min(block))
        if sample is None or key < sample[0]:
            sample = key, block
        troubled.update(basin)
    if sample is None:
        return 0, 0, '', '', ''
    _, block = sample
    start = min(block)
    prefix = path(graph, 0, start, live) if 0 in troubled else '-'
    return (4*len(troubled), int(0 in troubled), digits(word(start, b.n)),
            prefix, cycle(graph, block, b.n))


def paired(lines):
    return [tuple(map(int, row.split(',')[1])) for row in lines[1:]
            if row.endswith(',1,1')]


def experiment(lines, verbose=False):
    rules = paired(lines)
    if len(rules) != 288 or len(set(rules)) != len(rules):
        raise ValueError('cohort changed')
    sizes = ['n,rule,unreachable,max_shortest,blocked']
    fair = ['n,rule,can_avoid,zero_can_avoid,loop_start,from_zero,repeat']
    for n in (5, 7, 9, 11):
        board = Board(n)
        for rule in rules:
            targets, result = board.random_result(rule)
            if n < 9 and result[0]:
                raise ValueError('disagrees with first search')
            sizes.append(','.join(map(str, (n, digits(rule), *result))))
            if n < 9:
                adversary = fair_result(board, rule, targets)
                fair.append(','.join(map(str, (n, digits(rule), *adversary))))
        if verbose:
            print('checked', n, len(rules), 'rules on', len(board.reps), 'orbits', flush=True)
    return {'sizes':sizes, 'fair':fair}


if __name__ == '__main__':
    from pathlib import Path
    for name, rows in experiment(Path('passed.csv').read_text().splitlines(), True).items():
        Path(name+'.csv').write_text('\n'.join(rows)+'\n')
