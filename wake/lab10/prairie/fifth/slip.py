"""Fixed gear profiles on seven positions. No transition uses a target count."""
from collections import deque
from flow import settle, witness
from wheel import bit, write


def gear(mask, teeth, table, blind):
    result = []
    for s in range(14 if blind else 7):
        d, r = divmod(s, 7)
        f = bit(mask, r)
        slow = (r+3+bit(teeth, r)) % 7
        fast = (r-1) % 7
        def step(i):
            if blind:
                j = 2*d+(i & 1)
                return 7*bit(table, j)+(slow if bit(table, 4+j) else fast)
            return slow if bit(table, 2*i+f) else fast
        result.append((f, step(0), step(1), step(2), step(3)))
    return result


def profile(mask, teeth):
    for offset in range(7):
        r = [(offset-i) % 7 for i in range(7)]
        if all(bit(mask, v) == (i % 3 == 0) and
               (v+3+bit(teeth, v)) % 7 == r[j]
               for i, (v, j) in enumerate(zip(r, (3, 4, 5, 0, 1, 2, 3)))):
            return offset
    return '-'


def failure(moves, starts):
    queue = deque(starts)
    seen = set()
    while queue:
        r, k, origin, w = queue.popleft()
        if (r, k) in seen:
            continue
        seen.add((r, k))
        if k and moves[r][0] != (k == 3):
            return origin, w+'1'
        for x in (0, 1):
            queue.append((moves[r][1+2*(k == 0)+x], (k+x) % 4, origin, w+str(x)))
    return '-', '-'


def shifted(moves, wait):
    for orig in range(7):
        r = orig
        for _ in range(wait):
            r = moves[r][3]
        yield r, 0, orig, ''


def trace(moves, teeth, wait):
    paths = witness(7, moves, wait)
    for (r, k), (orig, w) in paths.items():
        for x in (0, 1):
            j = 1+2*(k == 0)+x
            z = moves[r][j]
            hold = z != (r-1) % 7
            alt = (r-1 if hold else r+3+bit(teeth, r)) % 7
            _, suffix = failure(moves, [(alt, (k+x) % 4, orig, '')])
            diff = any(bool(c) == bool(k) and moves[s][0] != moves[r][0]
                       and (moves[s][j] != (s-1) % 7) != hold for s, c in paths)
            yield orig, w, r, k, x, moves[r][0], int(hold), z, alt, int(diff), suffix


def slip():
    counts = [('mask','teeth','offset','live','blind','live_fail','blind_fail')]
    hits = [('mask','teeth','mode','table','W','offset')]
    cuts = [('mask','teeth','table','tooth','origin','error','new_W')]
    flips = [('mask','teeth','table','origin','prefix','r','k','x','f','hold',
              'next','alt','conditional','suffix')]
    for mask in range(1, 127):
        if any(((mask | mask << 7) >> i) % 128 < mask for i in range(7)):
            continue
        for teeth in range(128):
            offset = profile(mask, teeth)
            totals = []
            for blind in (False, True):
                n = 0
                for table in range(256):
                    moves = gear(mask, teeth, table, blind)
                    wait = settle(7, moves)
                    if wait is None:
                        continue
                    n += 1
                    code = f'{table:02x}'
                    hits.append((mask, teeth, 'blind' if blind else 'live', code, wait, offset))
                    if not blind:
                        for row in trace(moves, teeth, wait):
                            flips.append((mask, teeth, code, *row))
                        for i in range(7):
                            alt = gear(mask, teeth ^ (1 << i), table, False)
                            new = settle(7, alt)
                            cuts.append((mask, teeth, code, i,
                                         *failure(alt, shifted(alt, wait)),
                                         '-' if new is None else new))
                totals.append(n)
            counts.append((mask, teeth, offset, *totals, *(256-v for v in totals)))
    return {'gears.csv': counts, 'gear_hits.csv': hits, 'cuts.csv': cuts,
            'contacts.csv': flips}


if __name__ == '__main__':
    write(slip())
