"""Offline, read-only recheck. No imports from the generators."""
from collections import Counter
from hashlib import sha256
from itertools import product, combinations, combinations_with_replacement
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def table(file):
    with (ROOT / (file + '.txt')).open(encoding='utf-8') as f:
        next(f)
        for line in f:
            yield line.split()


def ints(file):
    for row in table(file):
        yield tuple(map(int, row))


def end(it):
    assert next(it, None) is None


def string(n, x):
    return format(x, '0%db' % n)[::-1]


def num(s):
    return int(s[::-1], 2)


def invert(s):
    return s.translate(str.maketrans('+-01', '-+10'))


def local(x, t, i, who):
    j = (i+1) % len(x)
    if who == 'A':
        legal = x[i] + x[j] == ('10' if t[i] == '+' else '01')
    else:
        assert who == 'B'
        legal = x[i-1]+x[i]+x[j]+x[(j+1) % len(x)] in ('1100', '0011')
    if not legal:
        return x
    bits = list(x)
    bits[i], bits[j] = bits[j], bits[i]
    return ''.join(bits)


def bridge(l, r):
    if l[1]+l[0]+r[0]+r[1] in ('1100', '0011'):
        return r[0]+l[1:], l[0]+r[1:]
    return l, r


def after_contact(x):
    return invert(x[0])+x[1:]


def flood(starts, adjacency):
    seen = set(starts)
    todo = list(seen)
    while todo:
        for v in adjacency[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    return seen


def reversed_graph(adj):
    result = [[] for _ in adj]
    for u, row in enumerate(adj):
        for v in row:
            result[v].append(u)
    return result


def blocks(adj):
    """Path-based SCC algorithm using a stack of candidate roots."""
    count = len(adj)
    labels = [-1]*count
    pre = [-1]*count
    active, roots = [], []
    index = total = 0
    for start in range(count):
        if pre[start] >= 0:
            continue
        stack = [(start, 0)]
        while stack:
            u, k = stack.pop()
            if k == 0:
                pre[u] = index
                index += 1
                active.append(u)
                roots.append(u)
            if k < len(adj[u]):
                stack.append((u, k+1))
                v = adj[u][k]
                if pre[v] < 0:
                    stack.append((v, 0))
                elif labels[v] < 0:
                    while pre[roots[-1]] > pre[v]:
                        roots.pop()
            elif roots[-1] == u:
                roots.pop()
                while True:
                    v = active.pop()
                    labels[v] = total
                    if v == u:
                        break
                total += 1
    assert not roots and not active and min(labels) >= 0
    return labels, total


def rotates(group, adj):
    """Actually close paths through an SCC root; test signed displacement modulo n."""
    nodes = list(group)
    ids = {x: i for i, x in enumerate(nodes)}
    links = [[ids[y] for y in adj[x]] for x in nodes]
    comp, _ = blocks(links)
    reverse = reversed_graph(links)

    def displacement(u, v):
        a, b = nodes[u], nodes[v]
        i = next(j for j in range(len(a)) if a[j] != b[j] and a[j] == '1')
        return 1 if b[(i+1) % len(a)] != a[(i+1) % len(a)] else -1

    forward, home = {}, {}
    for r in range(len(nodes)):
        if r in forward:
            continue
        for g, sign, dist in ((links, 1, forward), (reverse, -1, home)):
            dist[r] = 0
            todo = [r]
            while todo:
                u = todo.pop()
                for v in g[u]:
                    if v not in dist and comp[u] == comp[v]:
                        dist[v] = dist[u] + sign * displacement(u, v)
                        todo.append(v)
    for u, row in enumerate(links):
        for v in row:
            if comp[u] == comp[v]:
                turns, partial = divmod(forward[u]+displacement(u, v)+home[v], len(nodes[u]))
                assert not partial
                if turns:
                    return True
    return False


def status(adj, hits):
    ids, _ = blocks(adj)
    recurring = any(ids[u] == ids[v] for u, v in hits)
    good = flood({u for u, _ in hits}, reversed_graph(adj))
    return int(bool(hits)), int(recurring), int(len(good) == len(adj))


def alternating(x, links):
    k = x.count('1')
    start = after_contact(x)
    states, ids, adj, hits = [start], {start: 0}, [], []
    for i, u in enumerate(states):
        targets = list(links[u])
        if u.startswith('00' if u.count('1') == k else '11'):
            targets.append(after_contact(u))
        adj.append([])
        for v in targets:
            if v not in ids:
                ids[v] = len(states)
                states.append(v)
            j = ids[v]
            adj[-1].append(j)
            if v.count('1') != u.count('1'):
                hits.append((i, j))
    return len(adj), *status(adj, hits)


def templates(n):
    """Generate frozen landscapes by leaving signs on equal endpoints free."""
    frozen, internal = {}, {}
    for z in range(1 << n):
        x = string(n, z)
        choices, free, base, active_b = [], [], 0, False
        for i in range(n):
            j = (i+1) % n
            if x[i] == x[j]:
                free.append(i)
                continue
            slope = '+' if x[i] == '1' else '-'
            if slope == '-':
                base |= 1 << i
            b = local(x, None, i, 'B')
            active_b |= b != x
            y = list(x)
            y[i], y[j] = y[j], y[i]
            choices.append((i, slope, b != x, ''.join(y)))
        internal[x] = choices
        if active_b or not x.startswith('00'):
            continue
        allowed = [base]
        for i in free:
            allowed += [v | (1 << i) for v in allowed]
        for t in allowed:
            if t not in (0, (1 << n)-1):
                frozen.setdefault(t, []).append(x)
    return frozen, internal


def oriented(s, c):
    return s if c == '+' else invert(s[0]+s[:0:-1])


def theory(t, x):
    k = x.count('1')
    n = len(t)
    d = (t+t[0]).count('+-')
    legal = False
    for sign in '+-':
        u = oriented(t, sign)
        legal |= not any(u[i] == u[i-2] == '-' for i in range(n))
    lit = int(legal and k == d)
    invalid = (lit, 0, -1, -1)
    if t[1] != t[-1]:
        return invalid
    u = oriented(t, t[1])
    b = u.startswith('-')
    if b and t[1] == '+':
        return invalid
    # Exclude opposite boundaries of a pair which has no external input.
    port = 0 if t[1] == '+' else 1
    for j in range(n):
        if u[j-1] == u[(j+1) % n] == '-' and port not in (j, (j+1) % n):
            return invalid
    sinks = [i for i in range(n) if u[i-1] == '+' and u[i] == '-']
    v = x if t[1] == '+' else x[1::-1]+x[:1:-1]
    assert all(c == '0' or j in sinks for j, c in enumerate(v))
    assert len(sinks) == d
    alpha = 0 if 2 in sinks and u[3] == '+' else 1
    beta = 0 if b or (n-2 in sinks and u[-1] == '+') else 1
    return lit, 1+int(b), d+alpha-k, n-d-beta-k


def equivalent(machine, i, j, outputs):
    seen, todo = set(), [(i, j)]
    while todo:
        a, b = todo.pop()
        if a == b or (a, b) in seen:
            continue
        if min(a, b) < 0 or (outputs and machine[a][0] != machine[b][0]):
            return False
        seen.add((a, b))
        todo.extend(zip(machine[a][1:], machine[b][1:]))
    return True


def automata():
    machines, language = {}, {}
    small = iter(table('machines'))
    for row in table('alltypes'):
        h = int(row[0])
        assert h == len(machines)+1
        if h <= 131:
            assert row == next(small)
        f = tuple(tuple(map(int, step.split(','))) for step in row[1:])
        assert f not in machines.values()
        assert all(len(item) == 3 and 0 < item[0] < 16 and
                   all(-1 <= z < len(f) for z in item[1:]) for item in f)
        colors = list(range(len(f)))
        for i, j in combinations(range(len(f)), 2):
            assert not equivalent(f, i, j, True)
            if equivalent(f, i, j, False):
                colors[j] = colors[i]
        machines[h], language[h] = f, colors
    end(small)
    assert len(machines) == 326
    return machines, language


def environment(internal, t, frozen):
    todo = [after_contact(x) for x in frozen]
    transitions, rev, ready = {}, {}, {}
    while todo:
        x = todo.pop()
        if x in transitions:
            continue
        successors = [y for i, slope, any_b, y in internal[x] if any_b or slope == t[i]]
        transitions[x] = successors
        ready[x] = {'00': 1, '11': 2}.get(x[:2], 0)
        if ready[x]:
            todo.append(after_contact(x))
        for y in successors:
            rev.setdefault(y, []).append(x)
            todo.append(y)
    todo = [u for u in ready if ready[u]]
    while todo:
        u = todo.pop()
        for v in rev.get(u, ()):
            merged = ready[v] | ready[u]
            if merged != ready[v]:
                ready[v] = merged
                todo.append(v)
    return transitions, ready


def check_machine(x, links, ready, pred, machine, short, colors):
    start = frozenset(flood([after_contact(x)], links))
    assert rotates(start, links) == bool(pred[0])
    sets, stages, which = [start], ['+'], {start: 0}
    net, check = [], []
    for i, g in enumerate(sets):
        role = which[g]
        actual = machine[role]
        z = stages[i].count('+') - stages[i].count('-')
        assert all(v.count('1') - x.count('1') == z for v in g)
        net.append(z)
        check.append(role)
        options = {ready[v] for v in g}
        assert sum(2**a for a in options) == actual[0]
        if pred[1] == 1:
            assert options == {int(z < pred[3]) + 2*int(z > pred[2])}
        for marker, sign, col in (('00', '+', 1), ('11', '-', 2)):
            possible = [after_contact(v) for v in g if v.startswith(marker)]
            if not possible:
                assert actual[col] == -1
                continue
            h = frozenset(flood(possible, links))
            assert actual[col] >= 0
            if h not in which:
                sets.append(h)
                stages.append(stages[i]+sign)
                which[h] = actual[col]
            assert actual[col] == which[h]
    assert set(check) == set(range(len(machine)))
    assert list(dict.fromkeys(check)) == list(range(len(machine)))
    if short:
        answers = []
        for kind in (list(range(len(sets))), [colors[j] for j in check], check):
            answers.append(next((stages[i]+','+stages[j]
                                 for i, j in combinations(range(len(sets)), 2)
                                 if net[i] == net[j] and kind[i] != kind[j]), '.'))
        assert short[2:] == [str(len(sets)), str(len(set(net))),
                             str(len(set(colors))), *answers]
    return len(sets), len(start)


def singles(machines, colors):
    history, first, allrows = table('history'), table('first'), table('checked')
    small, weights, counts = [], Counter(), Counter()
    used = set()
    for n in range(4, 13):
        frozen, internal = templates(n)
        for key in sorted(frozen):
            t = string(n, key).translate(str.maketrans('01', '-+'))
            links, ready = environment(internal, t, frozen[key])
            counts['positions'] += len(links)
            for x in frozen[key]:
                predictions = theory(t, x)
                r = next(allrows)
                assert r[:3] == [str(n), t, x] and tuple(map(int, r[3:7])) == predictions
                h = int(r[7])
                if h not in used:
                    assert h == len(used)+1
                    used.add(h)
                old = next(history) if n <= 9 else None
                length, size = check_machine(x, links, ready, predictions,
                                             machines[h], old, colors[h])
                assert [length, size] == list(map(int, r[8:]))
                if old is not None:
                    a = next(first)
                    assert old[:2] == [str(len(small)+1), str(h)]
                    reach, *flags = alternating(x, links)
                    assert a[:3] == r[:3] and list(map(int, a[3:])) == [
                        size, reach, predictions[0], *flags]
                    small.append((t, x, predictions[0], tuple(flags), h))
                    counts['different'] += old[5] != '.'
                    counts['language'] += old[6] != '.'
                    counts['output'] += old[7] != '.'
                weights[n, h, predictions] += 1
                counts['groups'] += 1
                counts['subsets'] += length
        print('rings', n, 'cumulative', counts['groups'], flush=True)
    for it in (allrows, history, first):
        end(it)
    assert len(used) == 326 and counts == Counter(
        positions=2034959, groups=49166, subsets=195994,
        different=365, language=145, output=145)
    assert len(small) == 3362
    return small, weights


def check_pair(a, b):
    linked, nodes = {}, [(0, 0)]
    strong = True
    for v in nodes:
        i, j = v
        left, right = a[i], b[j]
        opts = [(h, k) for h in range(4) if left[0] & (1 << h)
                for k in range(4) if right[0] & (1 << k)]
        if any(not (h & k) for h, k in opts):
            strong = False
        pair = []
        for p, q in zip(left[1:], right[1:]):
            if min(p, q) >= 0:
                pair.append((p, q))
                if (p, q) not in nodes:
                    nodes.append((p, q))
            else:
                pair.append(None)
        linked[v] = pair
    # Walk lengths above the number of vertices must contain a loop.
    reachable = {(0, 0)}
    for _ in nodes:
        reachable = {w for v in reachable for w in linked[v] if w is not None}
    depth, root = 0, (0, 0)
    for r in range(1, len(nodes)+1):
        if root is None:
            break
        v = root
        for _ in nodes:
            u = linked[v][1]
            if u is None or linked[u][0] is None:
                break
            v = linked[u][0]
        else:
            depth = r
            break
        root = linked[root][0]
    assert bool(depth) == bool(reachable)
    return (int(bool(reachable)), int(strong), depth), len(nodes)


def products(machines, weights):
    pairs, work = {}, 0
    small = ints('joint')
    for i, j in combinations_with_replacement(machines, 2):
        result, length = check_pair(machines[i], machines[j])
        if j <= 131:
            assert next(small) == (i, j, *result)
        pairs[i, j] = pairs[j, i] = result
        work += length
    end(small)
    assert work == 382985
    total = Counter()
    by_size = {}
    for (n, a, p), (m, b, q) in product(weights, repeat=2):
        possible, robust, tail = pairs[a, b]
        lo, hi = max(p[2], q[2]), min(p[3], q[3])
        cond = bool(p[1] and q[1] and lo < hi)
        assert possible == cond and robust == (cond and p[1] == q[1] == 1)
        assert tail == (lo+1 if cond else 0)
        spin = p[0] * q[0]
        assert spin*possible == spin*robust == (spin and p[1] == q[1] == 1)
        key = (n, m)
        acc = by_size.setdefault(key, [0]*7)
        weight = weights[n, a, p] * weights[m, b, q]
        for i, val in enumerate((1, spin, possible, robust, possible*spin, robust*spin,
                                 tail == 1)):
            acc[i] += val * weight
        if n <= 9 and m <= 9:
            total[tail] += weight
    assert total == Counter({0: 11167690, 1: 900, 2: 26989, 3: 76161, 4: 30240, 5: 1064})
    assert list(ints('totals')) == [(n, m, *row[:6], 0, row[6])
                                    for (n, m), row in sorted(by_size.items()) if max(n, m) <= 9]
    assert list(ints('orders')) == [(n, m, *row) for (n, m), row in sorted(by_size.items())
                                    if n >= m]
    assert list(map(sum, zip(*by_size.values()))) == [
        2417295556, 952576, 6479661, 4045848, 270400, 270400, 16384]
    fib = [0, 1]
    for _ in range(12):
        fib.append(sum(fib[-2:]))
    for n in range(4, 13):
        count = sum(v for (k, _, p), v in weights.items() if n == k and p[:2] == (1, 1))
        assert count == 2*(fib[(n-2)//2+2]*fib[(n-3)//2+2]-1)
    return pairs


def physical(a, b):
    return invert(a[0]), b[0], invert(a[1]), b[1]


def direct_edges(a, b):
    t, s, l, r = physical(a, b)
    post = bridge(l, r)
    assert post != (l, r)
    states = [post]
    ids, edges, events, direct = {post: 0}, [], [], []

    def put(v, owner, edge):
        if v not in ids:
            ids[v] = len(states)
            states.append(v)
        edges[-1].append(ids[v])
        direct[-1].append((ids[v], owner, edge))

    for u, (x, y) in enumerate(states):
        edges.append([])
        direct.append([])
        for side, (land, z) in enumerate(((t, x), (s, y))):
            for i in range(len(z)):
                for who in 'AB':
                    v = local(z, land, i, who)
                    if v != z:
                        put((x, v) if side else (v, y), side, i)
        new = bridge(x, y)
        if new != (x, y):
            put(new, 2, 0)
            events.append((u, ids[new]))
    return states, direct, events, status(edges, events)


def isolate(t, root):
    g, todo = {}, [root]
    while todo:
        x = todo.pop()
        if x not in g:
            g[x] = {local(x, t, i, who) for i in range(len(x)) for who in 'AB'} - {x}
            todo.extend(g[x])
    return rotates(g, g)


def cut_check(row, i, j, states, adj, hits, slopes):
    labels = [16*num(x)+num(y) for x, y in states]
    order = sorted(range(len(states)), key=labels.__getitem__)
    assert row[:2] == [str(i), str(j)] and list(map(int, row[2].split(','))) == sorted(labels)
    assert len(row) == 11
    for choice, encoded in enumerate(row[3:]):
        blocked = divmod(choice, 4)
        rev = [[] for _ in states]
        for u, actions in enumerate(adj):
            for v, side, k in actions:
                if side != 2 and (side, k) != blocked:
                    rev[v].append(u)
        # A state is in layer h if it can make at least h further connections.
        previous = set(range(len(states)))
        values = [0]*len(states)
        while previous:
            current = flood({u for u, v in hits if v in previous}, rev)
            assert current < previous
            for v in current:
                values[v] += 1
            previous = current
        assert ''.join(str(values[k]) for k in order) == encoded
        side, k = blocked
        t = slopes[side]
        if k and t[1] == t[3]:
            for u, p in enumerate(states):
                x = p[side]
                edge = k
                if t[1] == '-':
                    x = x[1::-1]+x[:1:-1]
                    edge = 4-k
                bound = (x[0] == x[1]) + x[2:edge+1].count('0') + x[edge+1:].count('1')
                assert values[u] <= bound
        yield from values


def small_direct(small, pairs):
    direct, initial, cut = ints('direct'), ints('pairs'), table('cut')
    changes, frequency = Counter(), Counter()
    totals, eligible = Counter(), []
    for i, j in product(range(1, 79), repeat=2):
        a, b = small[i-1], small[j-1]
        t, s, x, y = physical(a, b)
        p, q = bridge(x, y)
        spin = int(isolate(t, p) and isolate(s, q))
        assert spin == a[2]*b[2]
        states, moves, events, (any_hit, weak, strong) = direct_edges(a, b)
        assert (weak, strong) == pairs[a[4], b[4]][:2]
        assert next(direct) == (i, j, len(states), spin, weak, strong)
        if weak:
            eligible.append((i, j))
        totals['direct'] += len(states)
        if max(i, j) > 22:
            continue
        alt = [spin, *(u*v for u, v in zip(a[3], b[3]))]
        observed = [spin, any_hit, weak, strong]
        opposite = int(any(states[u][0][:2] == '00' for u, _ in events))
        forward = int(any(states[u][0][:2] == '11' for u, _ in events))
        assert next(initial) == (i, j, len(states), *observed, opposite, forward, *alt)
        for k, (u, v) in enumerate(zip(alt, observed)):
            changes[k] += u != v
        frequency.update(cut_check(next(cut), i, j, states, moves, events, (t, s)))
        totals['pair'] += len(states)
    for it in (direct, initial, cut):
        end(it)
    assert [changes[k] for k in range(4)] == [0, 216, 17, 12]
    assert totals == Counter(direct=197230, pair=8044)
    assert frequency == Counter({0: 28550, 1: 29102, 2: 6244, 3: 456})
    return eligible


def constructions():
    def trial(n, stop, isolate):
        j = n//2 if stop else 2
        t = '+'*j+'-'+'+'*(n-j-1)
        x = '0'*(j+1)+'1'*(n-1-j) if stop else '001'+'0'*(n-3)
        pair = (invert(x), x)
        flow = [[0]*n, [0]*n]
        counts = Counter()

        def action(who, e):
            nonlocal pair
            out = []
            assert not stop or e != j
            for side, (z, grades) in enumerate(zip(pair, (invert(t), t))):
                new = local(z, grades, e, who)
                assert new != z
                out.append(new)
                flow[side][e] += int(z[e])-int(new[e])
                counts['other'] += 1
            pair = tuple(out)

        def event():
            nonlocal pair
            z = bridge(*pair)
            assert z != pair
            counts['+' if z[1][0] == '1' else '-'] += 1
            pair = z

        if stop:
            for target in range(j, 0, -1):
                event()
                for i in range(target):
                    action('A', i)
            for source in range(n-1, j, -1):
                for i in range(source, n):
                    action('A', i)
                event()
            assert counts['+']+counts['-'] == n-1
            return j, counts['+'], counts['-'], counts['other']
        before = pair
        event()
        after = pair
        action('A', 0)
        action('B', 2)
        for i in range(3, n):
            action('A', i)
        if not isolate:
            event()
        action('A', 1)
        assert pair == (after if isolate else before)
        assert flow == [[-1]*n, [1]*n]
        return sum(counts.values())

    assert list(ints('walks')) == [(n, trial(n, False, True), trial(n, False, False),
                                    *trial(n, True, False)) for n in range(4, 65)]


class Clocked:
    """Physical strings, with an independent table of every local inspection."""
    def __init__(self, left, right):
        t, s, x, y = physical(left, right)
        self.start = x+y
        self.n, self.N = len(t), len(t)+len(s)
        self.slopes = (t, s)
        self.local_cache = {}
        self.index = {}

    def actions(self, x):
        if x not in self.index:
            l, r = x[:self.n], x[self.n:]
            joined = ''.join(bridge(l, r))
            result = []
            for who in 'AB':
                arrays = []
                for t, u in zip(self.slopes, (l, r)):
                    key = t, u, who
                    if key not in self.local_cache:
                        self.local_cache[key] = [local(u, t, i, who) for i in range(len(u))]
                    arrays.append(self.local_cache[key])
                result.append([a+r for a in arrays[0]] + [l+b for b in arrays[1]])
            result[1].append(joined)
            self.index[x] = result
        return self.index[x]

    def both(self, x, i, j):
        a, b = self.actions(x)
        u, v = a[i], b[j]
        ab, ba = self.actions(u)[1][j], self.actions(v)[0][i]
        return ab, ba, (int(u != ab) if j == self.N else 0,
                        int(x != v) if j == self.N else 0)

    def graph(self, rounds):
        n = self.N
        nodes = [(self.start, p, 0) for p in range(n)]
        ids = {u: i for i, u in enumerate(nodes)}
        adj, marks = [], []
        for x, p, j in nodes:
            u, v = (p+1) % n, (j+1) % (n+1)
            if rounds:
                a, b, label = self.both(x, p, j)
                next_states = (a, u, v), (b, u, v)
            else:
                ar, br = self.actions(x)
                next_states = (ar[p], u, j), (br[j], p, v)
                label = (0, int(j == n and br[j] != x))
            row = []
            for y in next_states:
                if y not in ids:
                    ids[y] = len(nodes)
                    nodes.append(y)
                row.append(ids[y])
            adj.append(row)
            marks.append(label)
        return nodes, adj, marks

    def paired(self):
        n = self.N
        roots, nodes, ids = [], [], {}

        def number(state):
            if state not in ids:
                ids[state] = len(nodes)
                nodes.append(state)
            return ids[state]

        for p in range(n):
            ab, ba, hits = self.both(self.start, p, n)
            assert hits == (1, 1)
            for lit in (ab, ba):
                roots.append(number((lit, self.start, (p+1) % n, 0)))
        adj, labels = [], []
        for x, y, a, b in nodes:
            x0, x1, m = self.both(x, a, b)
            y0, y1, s = self.both(y, a, b)
            p, j = (a+1) % n, (b+1) % (n+1)
            adj.append((number((x0, y0, p, j)), number((x1, y1, p, j))))
            labels.append((m[0]+2*s[0], m[1]+2*s[1]))
        return roots, adj, labels

    def turn(self, x, p, j, choice, acc):
        for who in ((1, 0) if choice else (0, 1)):
            i = j if who else p
            y = self.actions(x)[who][i]
            if i == self.N:
                acc[0] += y != x
            elif i in (0, self.n):
                acc[1+(i == self.n)] += int(x[i])-int(y[i])
            x = y
        return x


def targets(adj, marks, classes, fair):
    inside = [0]*len(adj)
    for u, row in enumerate(adj):
        for k, v in enumerate(row):
            if classes[u] == classes[v]:
                inside[classes[u]] |= 1 << k
    return {u for u, row in enumerate(adj) for k, v in enumerate(row)
            if marks[u][k] and classes[u] == classes[v] and
            (not fair or inside[classes[u]] == 3)}


def clock_flags(adj, marks, n, paired):
    rev = reversed_graph(adj)
    comp, _ = blocks(adj)
    can = flood(targets(adj, marks, comp, not paired), rev)
    next_hit = flood({u for u, label in enumerate(marks) if any(label)}, rev)
    stuck = flood(set(range(len(adj))) - next_hit, rev)
    miss = [tuple(v if not mark else -1 for v, mark in zip(row, flags))
            for row, flags in zip(adj, marks)]
    quiet, count = blocks([[v for v in pair if v >= 0] for pair in miss])
    used = [0]*count
    for u, row in enumerate(miss):
        for k, v in enumerate(row):
            if v >= 0 and quiet[u] == quiet[v]:
                used[quiet[u]] |= (3 if paired else 1 << k)
    avoid = flood({u for u, label in enumerate(quiet) if used[label] == 3}, rev)
    return [(int(u in can), int(u not in stuck), int(u not in avoid)) for u in range(n)]


def functional(adj, marks):
    # Peel all in-trees. Mark actual cycles, then propagate outwards.
    incoming = [0]*len(adj)
    for v, _ in adj:
        incoming[v] += 1
    peeled = [u for u, n in enumerate(incoming) if n == 0]
    for u in peeled:
        v = adj[u][0]
        incoming[v] -= 1
        if not incoming[v]:
            peeled.append(v)
    ans = [-1]*len(adj)
    for u, degree in enumerate(incoming):
        if not degree or ans[u] >= 0:
            continue
        v, flags, loop = u, 0, []
        while True:
            flags |= marks[v][0]
            loop.append(v)
            v = adj[v][0]
            if v == u:
                break
        for v in loop:
            ans[v] = flags
    for u in reversed(peeled):
        ans[u] = ans[adj[u][0]]
    return ans


def phase(rule, states, adj, marks, fate, p):
    path = []
    seen = {}
    u = p
    while u not in seen:
        seen[u] = len(path)
        path.append(u)
        u = adj[u][0]
    mu = seen[u]
    totals = [0, 0, 0]
    for u in path[mu:]:
        assert rule.turn(*states[u], 0, totals) == states[adj[u][0]][0]
    assert totals[0] % 2 == 0 and int(totals[0] > 0) == fate[p]
    assert min(abs(totals[1]), abs(totals[2]))*2 >= totals[0]
    diff = [r for r, u in enumerate(path, 1) if fate[adj[u][1]] != fate[p]]
    first = int(rule.N+1 in diff)
    link = sum(i % (rule.N+1) == 0 for i in diff) - first
    return (mu, len(path)-mu, totals[0]//2, totals[1], totals[2],
            min(diff, default=0), first, link, len(diff)-first-link)


def scan(small, eligible):
    candidates = [i for i, (t, x, *_) in enumerate(small, 1)
                  if len(t) <= 6 and theory(t, x)[:2] == (1, 1)]
    main = list(product(candidates, repeat=2))
    extra = [pair for pair in eligible if pair not in main]
    assert len(main) == 324 and len(extra) == 238
    scans, phases = table('scans'), ints('phases')
    for key, ordered, reference in (
            ('M', main, [3528, 3506786, 408847, 324, 324, 0, 2640, 2584, 0, 44, 0, 0]),
            ('E', extra, [2254, 818821, 161699, 140, 122, 0, 861, 842, 0, 0, 0, 0])):
        combined = [0]*12
        changes = double = 0
        for i, j in ordered:
            rule = Clocked(small[i-1], small[j-1])
            size = rule.N
            ns, a, b = rule.graph(False)
            free = clock_flags(a, b, size, False)
            vertices = len(ns)
            del ns, a, b
            assert len(set(free)) == 1
            ns, a, b = rule.graph(True)
            paired = clock_flags(a, b, size, True)
            fixed = functional(a, b)
            gain = loss = 0
            for p in range(size):
                result = phase(rule, ns, a, b, fixed, p)
                assert next(phases) == (i, j, p, *paired[p], *result)
                changes += sum(result[:2])
                double += not result[2] and bool(result[3] and result[4])
                gain += not result[2] and bool(result[5])
                loss += bool(result[2] and result[5])
            summary = (size, vertices, len(ns), *free[0], *map(sum, zip(*paired)),
                       sum(fixed[:size]), gain, loss)
            row = next(scans)
            assert row[0] == key and tuple(map(int, row[1:])) == (i, j, *summary)
            combined = [v+w for v, w in zip(combined, summary)]
            del ns, a, b
        assert combined == reference
        assert (changes, double) == ((702332, 1492) if key == 'M' else (308155, 747))
        print('clocks', key, 'pairs', len(ordered), 'single changes tested', changes, flush=True)
    end(scans)
    end(phases)
    return sorted(main, key=lambda z: (sum(len(small[i-1][0]) for i in z), *z))


def winners(roots, adj, marks):
    rev = reversed_graph(adj)
    fixed = functional(adj, marks)
    general = [0]*len(roots)
    finite = [0]*len(roots)
    for side in (1, 2):
        allowed = [[v for v, k in zip(row, flags) if k in (0, side)]
                   for row, flags in zip(adj, marks)]
        comp, _ = blocks(allowed)
        good = {u for u, row in enumerate(adj) for v, k in zip(row, marks[u])
                if k == side and comp[u] == comp[v]}
        possible = flood(good, rev)
        limited = flood({u for u, status in enumerate(fixed) if status == side}, rev)
        for i, v in enumerate(roots):
            general[i] |= side if v in possible else 0
            finite[i] |= side if v in limited else 0
    return ''.join(map(str, general)), ''.join(map(str, finite))


def periodic(roots, adj, marks, n, a, b):
    rows = table('short')
    for k in range(1, 9):
        for choices in product([0, 1], repeat=k):
            values = []
            for p in range(n):
                v, t = roots[2*p+choices[n % k]], (n+1) % k
                seen, events = {}, []
                while (v, t) not in seen:
                    seen[v, t] = len(events)
                    bit = choices[t]
                    events.append(marks[v][bit])
                    v, t = adj[v][bit], (t+1) % k
                result = 0
                for flag in events[seen[v, t]:]:
                    result |= flag
                assert result in (0, 3)
                values.append(str(result))
            assert next(rows) == [str(a), str(b), ''.join(map(str, choices)), ''.join(values)]
    end(rows)


def loop_metrics(rule, p, prefix, cycle):
    assert len(prefix) > rule.N and cycle
    metrics = []
    for skip in (0, 1):
        x, i, j = rule.start, p, 0
        for t, bit in enumerate(prefix):
            if skip and t == rule.N:
                assert x == rule.start and j == rule.N
            else:
                x = rule.both(x, i, j)[int(bit)]
            i, j = (i+1) % rule.N, (j+1) % (rule.N+1)
        mark = x, i, j
        total = [0, 0, 0]
        for bit in cycle:
            x = rule.turn(x, i, j, int(bit), total)
            i, j = (i+1) % rule.N, (j+1) % (rule.N+1)
        assert (x, i, j) == mark and total[0] % 2 == 0
        assert 2*min(abs(total[1]), abs(total[2])) >= total[0]
        metrics.extend([total[0]//2, *total[1:]])
    return metrics


def common_schedules(small, main):
    expected = set()
    examples = Counter()
    shared = table('shared')
    sizes = 0
    first = None
    for i, j in main:
        ruler = Clocked(small[i-1], small[j-1])
        roots, adj, marks = ruler.paired()
        sizes += len(adj)
        good, fixed = winners(roots, adj, marks)
        assert next(shared) == list(map(str, (i, j, ruler.N, len(adj), good, fixed)))
        assert set(fixed) == {'0'}
        if first is None and set(good) != {'0'}:
            first = (i, j)
            periodic(roots, adj, marks, ruler.N, i, j)
        for index, value in enumerate(good):
            for choice in (0, 1):
                if int(value) & (1 << choice):
                    expected.add((i, j, index//2, index % 2, choice))
        examples.update(good)
    end(shared)
    assert first == (7, 29) and sizes == 2982533
    assert examples == Counter({'0': 4983, '1': 28, '2': 27, '3': 2018})
    print('shared states', sizes, 'witnesses', len(expected), flush=True)
    last = None
    for row in table('paths'):
        i, j, p, d, winner = map(int, row[:5])
        prefix, cycle = [bin(int(s, 16))[3:] for s in row[5:7]]
        if (i, j) != last:
            ruler = Clocked(small[i-1], small[j-1])
            last = (i, j)
        assert int(prefix[ruler.N]) == d
        expected.remove((i, j, p, d, winner))
        answers = loop_metrics(ruler, p, prefix, cycle)
        assert bool(answers[0]) == (winner == 0) and bool(answers[3]) == (winner == 1)
        assert answers == list(map(int, row[7:]))
    assert not expected
    cases = list(table('loops'))
    assert len(cases) == 2
    for winner, row in enumerate(cases):
        assert row[:5] == ['7', '29', '1', str(winner), '0']
        rule = Clocked(small[6], small[28])
        prefix, cycle = row[5:]
        assert loop_metrics(rule, 1, prefix, cycle) == (
            [1, 1, -2, 0, 2, -4] if not winner else [0, 2, -4, 1, 1, -2])
        assert len(cycle) == 90 and [i+1 for i, c in enumerate(cycle) if c == '1'] == [78, 82, 85]
        if winner:
            assert prefix == cycle[1:]


def gate(rule, state, fast, r, omit=False, counts=None):
    """One entire interval from just before a gateway check to the next."""
    x, i, rem = state
    z = x if omit else rule.actions(x)[1][rule.N]
    event = int(x != z)
    if counts is not None:
        counts[0] += event
    for b in range(rule.N+1):
        a_count = r if fast == 'A' else int((b-rem) % r == 0)
        for _ in range(a_count):
            y = rule.actions(z)[0][i]
            if counts is not None and i in (0, rule.n):
                counts[1+(i == rule.n)] += int(z[i])-int(y[i])
            z, i = y, (i+1) % rule.N
        if b < rule.N:
            y = rule.actions(z)[1][b]
            if counts is not None and b in (0, rule.n):
                counts[1+(b == rule.n)] += int(z[b])-int(y[b])
            z = y
    new_phase = 0 if fast == 'A' else (rem-rule.N-1) % r
    return (z, i, new_phase), event


def rate_trace(rule, p, rem, fast, r, show):
    a = b = rule.start, p, rem
    seen, data = {}, []
    counts = [[0]*3, [0]*3]
    while (a, b, not seen) not in seen:
        t = len(seen)
        seen[a, b, t == 0] = (t, [tuple(u) for u in counts])
        x, y = a, b
        a, emit = gate(rule, a, fast, r, False, counts[0])
        b, later = gate(rule, b, fast, r, t == 0, counts[1])
        assert a[1:] == b[1:]
        if show:
            row = list(map(str, (t, *x[1:])))
            for side, (z, mark) in enumerate(((x, emit), (y, later))):
                c = z[0]
                row.append(c[:rule.n]+'|'+c[rule.n:])
                row.append('x' if side and t == 0 else (
                    ('+' if c[0] == '1' else '-') if mark else '.'))
            data.append(row)
    mu, before = seen[a, b, False]
    if show:
        assert data == list(table('nine'))
    result = [mu, len(seen)-mu]
    for old, new in zip(before, counts):
        hits, l, s = [v-u for u, v in zip(old, new)]
        assert hits % 2 == 0 and 2*min(abs(l), abs(s)) >= hits
        result.extend([hits//2, l, s])
    return result


def speeds(small, main):
    records, examples = table('rates'), table('ratepaths')
    amounts, different = Counter(), set()
    for a, b in main:
        rule = Clocked(small[a-1], small[b-1])
        n = rule.N
        for fast, mult in (('A', range(1, 7)), ('B', range(2, 7))):
            for r in mult:
                roots = list(product(range(n), range(1 if fast == 'A' else r)))
                memo, answer, shift = {}, {}, {}
                for p, rem in roots:
                    cur = rule.start, p, rem
                    # A suppressed first opportunity is a permutation of first-use phases.
                    new, event = gate(rule, cur, fast, r, True)
                    assert new[0] == rule.start and not event
                    shift[p, rem] = new[1:]
                    path, marks = {}, []
                    while cur not in memo and cur not in path:
                        path[cur] = len(path)
                        cur, event = gate(rule, cur, fast, r)
                        marks.append(event)
                    status = memo[cur] if cur in memo else int(any(marks[path[cur]:]))
                    memo.update(dict.fromkeys(path, status))
                    answer[p, rem] = status
                assert set(shift.values()) == set(roots)
                flags = []
                for p, rem in roots:
                    label = answer[p, rem]+2*answer[shift[p, rem]]
                    flags.append(str(label))
                    if label in (1, 2):
                        different.add((a, b))
                        key = (a, b, fast, r, p, rem)
                        result = rate_trace(rule, p, rem, fast, r, key == (7, 29, 'B', 5, 7, 1))
                        assert next(examples) == list(map(str, (*key, *result)))
                        assert int(result[2] > 0)+2*int(result[5] > 0) == label
                        assert fast == 'B'
                amounts.update(flags)
                assert next(records) == list(map(str, (a, b, fast, r, ''.join(flags))))
    end(records)
    end(examples)
    assert amounts == Counter({'0': 88182, '1': 37, '2': 37, '3': 3472})
    assert len(different) == 17
    print('fixed rates', sum(amounts.values()), 'split', amounts['1']+amounts['2'], flush=True)


def diagram():
    from xml.etree.ElementTree import fromstring
    svg = fromstring((ROOT / 'gate.svg').read_text(encoding='utf-8'))
    groups = svg.findall('{*}g')
    assert len(groups) == 2
    frame = list(table('nine'))[3]
    for i, g in enumerate(groups):
        cells = g.findall('{*}circle')
        actual = ''.join('0' if x.get('fill') == '#FFFFFF' else '1' for x in cells)
        assert len(cells) == 9 and actual[:4]+'|'+actual[4:] == frame[3+2*i]
        assert [t.text for t in g.findall('{*}text') if t.text.isdigit()] == list('012301234')


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    for name, expected in FILES.items():
        data = (ROOT / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError('different file: '+name)
    print('file contents', len(FILES), flush=True)
    machines, color = automata()
    small, weights = singles(machines, color)
    pairs = products(machines, weights)
    eligible = small_direct(small, pairs)
    constructions()
    print('products, direct games, cuts and walks OK', flush=True)
    main = scan(small, eligible)
    common_schedules(small, main)
    speeds(small, main)
    diagram()
    print('OK')


FILES = {
    'CHECK.md': '9b281d3e9e59bfb59ef4d8bba5ed6ad8c945140b8490d0ed2b5c50759fa1988e',
    'CLOCK.md': '1b4392f7464eb60700deb7c48d7521472a2c06f5266bb65bd0485564c4a0d012',
    'FIRST_USE.md': '0e3090ad9ad9abf5742de4219d0707085b93450ed3f9b17d5feda450e702d95e',
    'PIVOT.md': '68325a73b912d7fd7440c5894d2f188a7a2745a078597c6aab2a4a01107beac8',
    'PLAN.md': 'a160f9310136590c2634cee323b435cff27ce5d47e58ce51854ce9ee6b4156b4',
    'PROOF.md': '5d7e97072d61997885b345f766246ea0ccea8b8cae3d06c8beeeefa5c624901d',
    'REPORT.md': '4406f42048a893e77f6c3210649eda2a0478434097ff36eb6c612ddd9e090140',
    'THRESHOLD.md': '927e48489c762d197790fd14146fea30d23b2b460b1357e6a827e842b8fa08d0',
    'alltypes.txt': '582c3f3f53607c5c38cda34a9fa307d20c131a2b5c3f8f64306562655429645b',
    'checked.txt': 'f0305c406975badccb5439bf83b891336193610937ea3fcb460cb1a5799a17af',
    'clocks.py': '0e708407bbaf1214e25d33f9ee198ba2fca2f3eb523b6e06f7bce3159c63e0fd',
    'contact.py': 'a0267d27f52c8339f22e7a3cbc994b04b5e84ff5ca8ff75b5cb782b4e6ba35a5',
    'cut.py': '0c84ddd084abf7b2e94359cdee5208e67409e68ae3820ae763274252949f4de7',
    'cut.txt': 'e2c41a2961580de020a953fe589abec29b69c546d8a3fa3a802f18698ffa94a1',
    'direct.txt': '3efb0cb5865ca37256a0da9ee46373a8c8dc41cba63105fc20fc6c3902cc6ceb',
    'first.py': '14b2bc4494c8400e69ebb13f0ed01b3d4b10ba3b982c5fdcb35f4755101a787d',
    'first.txt': '538e768cc80d408600e8d121f2e4c9072bd16a754c6d2eb89a62ca9b57c8100f',
    'fork.py': 'd92483a4ebd343b824cd11ea0583ec0836e098456783be670f14cf133d2df806',
    'gate.svg': '5a93a741263b298067008a829ed6b8fdc3ac769454bbe8f146bbb4e4ab73cc42',
    'history.txt': '0343496236fa128f69ac3a26250e02d90aa2cf2536952dfb32eca6d2b82bb44c',
    'joint.txt': 'dc523ce31b6139b8d68152ccb65903938ee50cd66e4dfad4d84408685eb92fc6',
    'limits.py': '804fa5847d1402635a6fa5f07a70cef0acce0fcccb58cb69aaaeb627b89b1c6f',
    'loops.txt': '69221933224cb36cc5f8c3487187c43641c83d9e93c1b8366a3b941dd3306071',
    'machines.txt': '767d6d17cc518417620c6821169fee6f5431d69b63a2b17897a065edd502a84c',
    'nine.txt': '3d93fabae9ff1729a63ab2e8057830a5fa8e02544fd2e64f8956ca4bc44b6560',
    'orders.txt': 'addc424567d274f2a749dfb950405c7463baf0ee133a37ca1243d32ad463571d',
    'pairs.txt': 'a09d1d4db938804444881f402d663866dbc310b7bcfc98323fd6de4307220e36',
    'paths.txt': 'e2d39e96d12e7c3223579e4d509236ccf294c46bf39a0ab74e610cf62f83a615',
    'phases.txt': '8a86710adb4ec26cb56107e3dee7c5732ecdcf187124303411d528e2b3eae859',
    'ratepaths.txt': '1e52fc2d4fe90bcf87d86292f42b577cd6b8939a7100d9e8fd036b160abb27c2',
    'rates.txt': '840fa89ede7e21f01b7f51ecdb1c2f6e468bba68feb22a1ff04c449df655230f',
    'scans.txt': '9c5585c9c6b41e3963950b3ae69da0bd528f74e584e1e47aae8167ffecdfc1e9',
    'shared.txt': 'ef739565f394d715bc45eabbabcf20c8c257657dee185eab340fb1648f97cc91',
    'short.txt': '50a217c8617fef3cfea83c98ffa9c89ce99e1d4f309433917cf650f458fd8712',
    'totals.txt': '5d4d58cb15d5fab9147dad135d7618d155aeff35d7a958b3979d85bd5197a662',
    'walks.py': '81b4235c6128d424c76edd06883f8f3b578be1baf5d998797c465ed342b58c5f',
    'walks.txt': '89234f5df1d1cb34fc5745ca9cf448c7490509ba4016df6cecde9266aae08b2b',
    'witnesses.py': 'afdbee5e6cca5a245dc0d8611f3ae8d15e77c0c66ab4156aae0fbc95316471eb',
}


if __name__ == '__main__':
    run()
