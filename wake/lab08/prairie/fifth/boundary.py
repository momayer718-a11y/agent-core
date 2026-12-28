"""Independent labelled cars, static prediction, and two consecutive gate rounds."""
from collections import Counter
from functools import cache
from phases import unpack
from stress import orbit, patterns
from traffic import tick


@cache
def geometry(n):
    east = []
    south = []
    phase = []
    for i in range(n*n):
        r, c = divmod(i, n)
        east.append(r*n+(c+1) % n)
        south.append((r+1) % n*n+c)
        phase.append((r+c) % n)
    return east, south, phase


@cache
def influences(n, i, direction):
    """Potential successors, keyed by the original cell and direction."""
    east, south, phase = geometry(n)
    followers = []
    for j in range(n*n):
        if i == j:
            continue
        if direction == 1:
            if east[east[j]] == i:
                followers.append((j, 1))
            if phase[i] == (phase[j]+1) % n:
                followers.append((j, 2))
        else:
            if south[south[j]] == i:
                followers.append((j, 2))
            if phase[i] == (phase[j]+2) % n:
                followers.append((j, 1))
    return followers


def reach(n, b, root):
    reached = {root}
    stack = [root]
    while stack:
        i = stack.pop()
        for j, d in influences(n, i, b[i]):
            if b[j] == d and j not in reached:
                reached.add(j)
                stack.append(j)
    return reached


def tracked(n, b, rounds):
    """Each car retains its initial cell as ID. Compare to the static closure."""
    east, south, _ = geometry(n)
    groups = [[i for i, d in enumerate(b) if d == k] for k in (1, 2)]
    pos = list(range(n*n))
    busy = {i for i, d in enumerate(b) if d}
    delays = []
    for t in range(rounds):
        for cars, ahead in zip(groups, (east, south)):
            moves = []
            for i in cars:
                j = ahead[pos[i]]
                if j in busy or (t == 0 and j == 0):
                    delays.append(i)
                else:
                    moves.append((i, j))
            for i, j in moves:
                busy.remove(pos[i])
                busy.add(j)
                pos[i] = j
    return delays


def boundary():
    yield ('n target result count max_pre max_period predicted_loss actual_loss '
           'set_errors repeat_errors total_errors witness').split()
    for n in (3, 4, 5):
        totals = {}
        examples = {}
        for st in patterns(n):
            if st[0] >> (n-1) & 1:
                target, root = 'E', n-1
            elif st[1] >> (n*n-n) & 1:
                target, root = 'S', n*n-n
            else:
                continue
            after, moved = tick(n, st, 1)
            kind, lead, period, loss, transient = orbit(n, after, 1024)
            assert kind == 'full' and not loss
            board = unpack(n, st)
            predicted = reach(n, board, root)
            actual = tracked(n, board, 1+lead+period)
            total_loss = n*n-board.count(0)-moved+transient
            after2, _ = tick(n, after, 1)
            kind2, lead2, period2, _, _ = orbit(n, after2, 1024)
            key = (target, kind2)
            d = totals.setdefault(key, Counter())
            d['count'] += 1
            d['max_pre'] = max(d['max_pre'], lead2)
            d['max_period'] = max(d['max_period'], period2)
            d['predicted_loss'] += len(predicted)
            d['actual_loss'] += len(actual)
            d['set_errors'] += int(predicted != set(actual))
            d['repeat_errors'] += int(len(actual) != len(set(actual)))
            d['total_errors'] += int(len(actual) != total_loss)
            if kind2 != 'full':
                text = ''.join(map(str, board))
                examples[key] = min(examples.get(key, text), text)
        for key, d in sorted(totals.items()):
            yield [n, *key, *(d[name] for name in (
                'count', 'max_pre', 'max_period', 'predicted_loss', 'actual_loss',
                'set_errors', 'repeat_errors', 'total_errors')), examples.get(key, '')]
