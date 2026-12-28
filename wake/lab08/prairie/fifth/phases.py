"""Construct full speed, preserving lanes and discarding as few cars as possible."""
from collections import Counter
from itertools import product
from traffic import candidate, indices, mixed, rings, tick


def lanes(n, state):
    east = [0]*n
    south = [0]*n
    for i in indices(state[0]):
        east[i//n] += 1
    for i in indices(state[1]):
        south[i % n] += 1
    return tuple(east + south)


def best(n, counts):
    a, b = max(counts[:n]), max(counts[n:])
    def choices():
        for u in range(a+1):
            for v in range(b+1):
                if u+v+max(u, v) <= n:
                    loss = sum(max(0, x-u) for x in counts[:n])
                    loss += sum(max(0, x-v) for x in counts[n:])
                    yield loss, u, v
    return min(choices())


def layout(n, counts, u, v):
    pairs = min(u, v)
    east = [3*i+1 for i in range(pairs)]
    south = [3*i for i in range(pairs)]
    east.extend(3*pairs+2*i for i in range(u-pairs))
    south.extend(3*pairs+2*i for i in range(v-pairs))
    e = sum(1 << (r*n+(p-r) % n) for r, k in enumerate(counts[:n]) for p in east[:k])
    s = sum(1 << (((p-c) % n)*n+c) for c, k in enumerate(counts[n:]) for p in south[:k])
    assert not e & s
    assert lanes(n, (e, s)) == tuple(min(k, u if i < n else v) for i, k in enumerate(counts))
    return e, s


def reflect(n, state):
    e, s = 0, 0
    for i in indices(state[0]):
        r, c = divmod(i, n)
        e |= 1 << (r*n + (-2*r-c) % n)
    for i in indices(state[1]):
        r, c = divmod(i, n)
        s |= 1 << (((-2*c-r) % n)*n+c)
    assert not e & s and lanes(n, (e, s)) == lanes(n, state)
    return e, s


def trial(n, state):
    cars = sum(x.bit_count() for x in state)
    slow = stop = moves = 0
    for t in range(1, 48*n+1):
        state, steps = tick(n, state)
        if not slow and steps < cars:
            slow = t
        if t > 48*n-96:
            moves += steps
        if steps == 0:
            stop = t
            break
    return [int(not slow or slow > n), slow, stop, moves]


def designs():
    yield ('n seed before status a b cars lost u v full slow stop moves '
           'mirror_full mirror_slow mirror_stop mirror_moves').split()
    for n, base in ((24, 61000), (48, 62000)):
        for seed in range(base, base+160):
            frozen, stop, _, status = candidate(n, seed)
            row = [n, seed, stop, status]
            if not stop or status != 'in':
                yield row + ['']*14
                continue
            c = lanes(n, frozen)
            lost, u, v = best(n, c)
            flow = layout(n, c, u, v)
            mirror = reflect(n, flow)
            assert reflect(n, mirror) == flow
            assert sum(x.bit_count() for x in flow) == sum(c)-lost
            yield row + [max(c[:n]), max(c[n:]), sum(c), lost, u, v,
                         *trial(n, flow), *trial(n, mirror)]


def scalar(n, board, gate=None, phase=None):
    """0 empty, 1 east, 2 south. Direct synchronous snapshots, no bit shifts."""
    moves = 0
    for direction in (1, 2):
        after = list(board)
        for i, car in enumerate(board):
            if car != direction:
                continue
            r, c = divmod(i, n)
            j = ((r+(car == 2)) % n)*n + (c+(car == 1)) % n
            if j == gate and phase in (None, car):
                continue
            if not board[j]:
                after[i] = 0
                after[j] = car
                moves += 1
        board = tuple(after)
    return board, moves


def unpack(n, state):
    return tuple((state[0] >> i & 1) + 2*(state[1] >> i & 1) for i in range(n*n))


def pack(board):
    return tuple(sum(1 << i for i, x in enumerate(board) if x == k) for k in (1, 2))


def small():
    n = 3
    tally = Counter()
    flows = set()
    for b in product(range(3), repeat=9):
        st = pack(b)
        c = tuple(b[3*i:3*i+3].count(1) for i in range(3)) + tuple(b[i::3].count(2) for i in range(3))
        assert c == lanes(n, st)
        x = b
        speeds = []
        for t in range(n):
            x, moved = scalar(n, x)
            speeds.append(moved)
            if t == 0:
                assert tick(n, st) == (pack(x), moved)
        if min(speeds) == sum(c):
            assert x == b
            flows.add(c)
            tally['full_boards'] += 1
        cycles = rings(n, st)
        if any(mixed(st, ring) for ring in cycles):
            tally['mixed_boards'] += 1
            for _ in range(n*sum(c)+1):
                if moved == 0:
                    break
                x, moved = scalar(n, x)
            tally['mixed_stops'] += int(moved == 0)
        elif cycles:
            tally['pure_only'] += 1
            visited = set()
            while moved and x not in visited:
                visited.add(x)
                x, moved = scalar(n, x)
            if moved:
                tally['pure_keeps_moving'] += 1
                tally.setdefault('pure_witness', ''.join(map(str, b)))
        tally['boards'] += 1
    tally['full_vectors'] = len(flows)
    opt = {}
    for b in product(range(3), repeat=9):
        c = lanes(n, pack(b))
        if c not in opt:
            opt[c] = sum(c)-max(sum(q) for q in flows if all(x <= y for x, y in zip(q, c)))
        lost, u, v = best(n, c)
        built = unpack(n, layout(n, c, u, v))
        good = True
        for _ in range(n):
            built, steps = scalar(n, built)
            good &= steps == sum(c)-lost
        tally['construction_errors'] += int(not good)
        tally['capacity_errors'] += int((c in flows) != (max(c[:3])+max(c[3:])+max(c) <= n))
        tally['loss_errors'] += int(lost != opt[c])
        tally['rearrange_without_loss'] += int(c in flows)
    tally['all_vectors'] = len(opt)
    yield ['measure', 'value']
    yield from sorted(tally.items())
