"""Independent audit. Only the CSVs are inputs, never the sweep programs."""
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok, context):
    if not ok:
        raise AssertionError(context)


def table(name, columns):
    lines = (HERE / (name+'.csv')).read_bytes().decode('ascii').splitlines(True)
    check(lines.pop(0) == columns+'\n', name)
    for i, line in enumerate(lines, 2):
        row = tuple(int(x) for x in line.split(','))
        check(','.join(map(str, row))+'\n' == line, (name, i))
        yield row


def exhaust(rows):
    check(next(rows, None) is None, 'unexpected trailing row')


def track(n, d, expiry, beads, mode, unbraked=(), wind=True):
    """Absolute positions, absolute release dates, absolute deadline.
    Modes: two, three, fading. A move ending on the deadline still counts.
    """
    pos = [z for z, wait in beads]
    release = [wait for z, wait in beads]
    car = 0
    power_until = d
    grace = int(mode == 'fading')
    history = []
    indexes = {}
    slow = []
    contacts = []
    for t in range(100001):
        key = (expiry-t, max(0, power_until-t) if not wind else 0,
               tuple(((z-car) % n, max(0, r-t)) for z, r in zip(pos, release)))
        if expiry == t:
            return history, [], contacts, slow
        if key in indexes:
            return history, history[indexes[key]:], contacts, slow
        check(t < 100000, ('audit cutoff', n, d, beads, mode))
        indexes[key] = t
        history.append(key)
        tick = t+1
        if mode == 'two':
            speed = 2 if wind or tick <= power_until else 1
        elif grace and tick == expiry:
            speed = 2
            slow.append(t)
        else:
            speed = 3
        car += speed
        for j in range(len(pos)):
            if tick > release[j]:
                pos[j] += 1
            if pos[j] % n == car % n:
                contacts.append((tick, j))
                expiry = tick+d+grace
                if j not in unbraked:
                    release[j] = tick+d
    raise AssertionError('unreachable')


def audit_one():
    data = table('single', 'n,d,gap,first,skip,end,period,cut_min,cut_max,'
                 'free_end,free_period,unwound_end,unwound_period')
    counts = Counter()
    for n in range(5, 41):
        for d in range(1, 9):
            if d >= n:
                continue
            for x in range(1, n):
                first = x if x <= d else 0
                p = n//2 if first and n % 2 == 0 and n <= 2*d else 0
                skip = x+(n+1)//2 if first and n < 2*d and n % 2 else 0
                end = x+p if p else first+d
                lanes = [(x, 0)]
                h, c, hits, _ = track(n, d, d, lanes, 'two')
                check((len(h), len(c), hits[0][0] if hits else 0)
                      == (end, p, first), (n, d, x))
                check(all(b[0][1] for a, _, b in c), ('rolling', n, d, x))
                cut = []
                for a, _, b in c:
                    path, loop, *_ = track(n, d, a, b, 'two', (0,))
                    check(not loop, (n, d, x, 'phase'))
                    cut.append(len(path))
                # An old brake can outlast the next contact. A second return
                # is possible before free motion permanently separates them.
                last = 2*n-d if 2*d >= 3*p and p else p
                check(sorted(cut) == list(range(d+last-p+1, d+last+1)), cut)
                off, oc, *_ = track(n, d, d, lanes, 'two', (0,))
                raw, rc, *_ = track(n, d, d, lanes, 'two', wind=False)
                check(not oc and not rc and len(off) == first+d, (n, d, x))
                wanted = (n, d, x, first, skip, end, p, min(cut, default=0),
                          max(cut, default=0), first+d, 0, len(raw), 0)
                check(next(data) == wanted, wanted)
                counts['total'] += 1
                counts['live'] += int(bool(p))
                counts['phases'] += p
                counts['miss'] += int(not first)
                counts['skip'] += int(bool(skip))
    exhaust(data)
    check(counts == dict(total=6142, live=104, phases=549, miss=4916, skip=92),
          counts)
    return counts


def lifespan(n, d, a, beads, mode, off):
    path, cycle, *_ = track(n, d, a, beads, mode, off)
    return -1 if cycle else len(path)


def controls(n, d, a, beads, mode):
    return tuple(lifespan(n, d, a, beads, mode, off)
                 for off in ((0,), (1,), (0, 1)))


def audit_two(fade):
    mode = 'fading' if fade else 'two'
    name = 'fade' if fade else 'pair'
    header = 'n,d,x,y,first,end,period,'
    if fade:
        header += 'slow,slow_cycle,'
    header += 'off_x,off_y,off_both,roll,strict'
    data = table(name, header+',target' if fade else header)
    phases = table('trial' if fade else 'phase',
                   'n,d,x,y,phase,a,gap_x,b_x,gap_y,b_y,'
                   'off_x,off_y,off_both,drop_x,drop_y')
    counts = Counter()
    for n in (range(6, 61, 2) if fade else range(5, 41)):
        for d in range(1, 11 if fade else 9):
            if d >= n or (n % 2 == 0 and d >= n//2):
                continue
            for x, y in combinations(range(1, n, 2 if fade else 1), 2):
                loc = n, d, x, y
                beads = [(x, 0), (y, 0)]
                h, c, hits, slow = track(n, d, d+int(fade), beads, mode)
                start = len(h)-len(c)
                f = hits[0][0] if hits else 0
                init = controls(n, d, d+int(fade), beads, mode)
                roll = all(0 < sum(b[j][1] == 0 for a, _, b in c) < len(c)
                           for j in (0, 1))
                strict = roll and -1 not in init
                for k, (a, _, b) in enumerate(c):
                    cut = controls(n, d, a, b, mode)
                    drop = tuple(lifespan(n, d, a, [b[j]], mode, ())
                                 for j in (1, 0))
                    strict &= -1 not in cut+drop
                    wanted = (*loc, k, a, *b[0], *b[1], *cut, *drop)
                    check(next(phases) == wanted, wanted)
                    if not fade:
                        check(min(drop+cut[:2]) > 0 and
                              (cut[2] < 0) == (n < 2*d), wanted)
                expected = (*loc, f, len(h), len(c))
                if fade:
                    check(f == (d+1 if 2*d+1 in (x, y) else 0), loc)
                    for deadline in (d, d+1):
                        u, v, w, _ = track(n, d, deadline, beads, 'three')
                        check(not w and not v and len(u) == deadline, loc)
                    r = (y-x)//2
                    aim = (d % 2 == 0 and n in range(4*d+5, 5*d+1)
                           and x == 2*d+1 and (n-d)//2-d <= r <= d)
                    sc = sum(i >= start for i in slow)
                    expected += (len(slow), sc, *init, int(roll), int(strict),
                                 int(aim))
                    check(not aim or (strict and len(slow) == 1 and not sc), loc)
                    counts['aim'] += int(aim)
                    counts['recovered'] += int(bool(c) and not sc)
                    counts['clean'] += int(strict and not sc and len(slow) == 1)
                    counts['slow'] += int(sc > 0)
                else:
                    p = n-d if n > 2*d else 2*n-d
                    live = x <= d and p-d <= y-x <= d
                    check((x if x <= d else 0) == f, loc)
                    check(len(c) == (p if live else 0), loc)
                    check(len(h) == (d if not f else x+d if y-x > d else y+d), loc)
                    check(strict == (live and n > 2*d), loc)
                    check(min(init[:2]) > 0 and
                          (init[2] < 0) == (x <= d and n-d <= y-x <= d), loc)
                    expected += (*init, int(roll), int(strict))
                check(next(data) == expected, expected)
                counts['total'] += 1
                counts['live'] += int(bool(c))
                counts['phases'] += len(c)
                counts['strict'] += int(strict)
                counts['miss'] += int(not f)
                counts['reverse'] += int(not c and init[2] == -1)
    exhaust(data)
    exhaust(phases)
    if fade:
        check(counts == dict(total=44454, live=279, phases=3379, strict=75,
                             miss=40270, reverse=103, aim=10, recovered=216,
                             clean=55, slow=63), counts)
    else:
        check(counts == dict(total=78219, live=807, phases=7805, strict=749,
                             miss=55349, reverse=151), counts)
    return counts


if __name__ == '__main__':
    print('one', audit_one())
    print('two', audit_two(False))
    print('fading', audit_two(True))
