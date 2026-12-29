"""Independent absolute-coordinate check of continuous motion.
A quarter time unit is used only if no pair can cross in its interior.
"""
from collections import Counter
from audit import check, same


def advance(state, burst, miss=False, full=False):
    t, stop, car, lines = state
    dc = 4 if t+8 < stop or full else 2
    shifted = []
    event = 0
    for j, (pos, release, relax) in enumerate(lines):
        step = 2 if t < relax else 3 if t < release else 4
        delta = step-dc
        if delta:
            dist = ((car-pos if delta > 0 else pos-car) % 36) or 36
            check(dist >= abs(delta), ('inside step crossing', t, pos, car, delta))
            if dist == abs(delta):
                event |= 1 << j
        shifted.append((pos+step, release, relax))
    active = event & ~2 if miss else event
    for j, (pos, release, relax) in enumerate(shifted):
        if active & (1 << j):
            shifted[j] = (pos, t+61, t+1+burst if release <= t+1 else relax)
    return (t+1, t+33 if active else stop, car+dc, tuple(shifted)), event


def relative(state):
    t, stop, car, lines = state
    return (stop-t, tuple(((pos-car) % 36, max(release-t, 0), max(relax-t, 0))
                          for pos, release, relax in lines))


def follow(state, burst, full=False):
    start = state[0]
    seen = {}
    hits = []
    for iteration in range(100001):
        now, expiry = state[:2]
        if now == expiry:
            return (now-start, 0, 0, 0, 0), hits, []
        loc = relative(state)
        if loc in seen:
            cycle = [(s, mask) for s, mask in hits if s[0] > seen[loc]]
            period = now-seen[loc]
            cast = 0
            times = []
            for s, mask in cycle:
                times.append(s[0])
                cast |= mask
            gaps = [v-u for u, v in zip(times, times[1:]+[times[0]+period])]
            return (-1, cast, period, min(gaps), max(gaps)), hits, cycle
        seen[loc] = now
        state, hit = advance(state, burst, full=full)
        if hit:
            hits.append((state, hit))
    raise AssertionError(('absolute audit cutoff', start))


def origin(i, j):
    return (0, 32, 0, ((0, 60, 0), (-2*i, 0, 0), (-2*j, 0, 0)))


def fork(i, j, k):
    state = origin(i, j)
    times = []
    for _ in range(500):
        state, hit = advance(state, k, miss=(len(times) == 2))
        if hit == 2:
            times.append(state[0])
        if len(times) == 3:
            return times, state
    raise AssertionError((i, j, k))


def audit_motion():
    ordinary, fault = [], []
    summary = Counter()
    for k in range(5):
        for i in range(1, 18):
            for j in range(i+1, 18):
                start = origin(i, j)
                prior = (*start[:3], start[3]+((16, 40, 0),))
                check(follow(prior, k)[0] == (-1, 9, 36, 16, 20), prior)
                stable, before, base = follow(start, k)
                eligible = stable[1] == 3 and all(not x & 4 for _, x in before)
                ordinary.append((k, i, j, *stable, int(eligible)))
                check(eligible == (i <= 8), (k, i, j))
                if not eligible:
                    check(stable == (32, 0, 0, 0, 0), stable)
                    continue
                times, entry = fork(i, j, k)
                t, end, car, lines = entry
                check(times == [24+i, 60+i-k, 96+i-k], times)
                ttl, lanes = relative(entry)
                check(ttl == 8+i+k and (-lanes[2][0]) % 36 == 2*(j-i), lanes)
                result, path, cycle = follow(entry, k)
                without = follow((t, end, car, lines[:2]), k)[0]
                restored = (t, end, car, lines[:2]+((car-2*j, 0, 0),))
                reset = follow(restored, k)[0]
                fast = follow(entry, k, True)[0]
                check(fast[:2] == (ttl, 0), fast)
                strict = int(result[1] == 5 and without[0] > 0 and reset[0] > 0)
                z = j-i
                dx = i+k
                winner = (0 if min(dx, z) > 8 else 7 if dx == z
                          else 3 if dx < z else 5)
                check(result[1] == winner, (result, winner))
                check(strict == (dx > 8 and z <= 8 and j > 8), (k, i, j, result))
                tie = int(any(mask == 6 for _, mask in path))
                hit_last = int(bool(path) and path[0][0][0] == end)
                paired = int(i+j < 18)
                if paired:
                    check(relative(fork(i, i+j, k)[1]) == relative(restored), entry)
                late = [-2]*7
                if strict:
                    check([s for _, s in cycle].count(4) == 1, cycle)
                    check(result[3:] == tuple(sorted((12+z+k, 24-z-k))), result)
                    basegap = 24-i-k
                    postgap = 24-z-k
                    same_length = int(result[3:] == stable[3:])
                    late = [same_length, int(postgap == basegap)]
                    replies = {}
                    for (now, stop, pos, tracks), mask in cycle:
                        replies[mask] = follow((now, stop, pos, tracks[:2]), k)[0]
                    a, b = replies[1], replies[4]
                    check((a[1], b[1]) == ((3, 3) if z >= 4 else (0, 0)), (a, b))
                    late += [a[0], b[0], a[1], b[1], int(i < 8 and z < 4 and 0 < k < 4)]
                    summary.update(strict=1, persistent=int(not a[1]),
                                   different=1-same_length, paired=paired, interior=late[-1])
                fault.append((k, i, j, *times, ttl, 2*z, *result, *without[:2],
                              *reset[:2], *fast[:2], strict, tie, hit_last, paired, *late))
    verify = Counter((r[9], r[19]) for r in fault)
    check(verify == {(0, 0): 20, (3, 0): 240, (5, 0): 140,
                     (7, 0): 30, (5, 1): 70}, verify)
    check(summary == dict(strict=70, persistent=20, different=59, paired=20,
                          interior=5), summary)
    return ordinary, fault, summary


if __name__ == '__main__':
    ordinary, fault, summary = audit_motion()
    same('continuous', (row[1:] for row in ordinary if not row[0]))
    same('slip', (row[1:20] for row in fault if not row[0]))
    same('brakes', ordinary)
    same('repair', fault)
    print(summary)
