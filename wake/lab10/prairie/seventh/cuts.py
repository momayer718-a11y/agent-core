"""Second registration. Swap physical rings once, then test actual feedback."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
from typing import NamedTuple

from junction import BED, LIMIT, START, csv_text, lower, save, upper

ROOT = Path(__file__).resolve().parent


def candidates(m):
    # One specified 2,4 at 8,10,14. Fill to 8+m by steps 2 or 3.
    def visit(t, x):
        if t == 8 + m:
            if not (x & (1 << (m - 3))):
                yield x
        elif t < 8 + m:
            x |= 1 << (-t % m)
            yield from visit(t + 2, x)
            yield from visit(t + 3, x)
    yield from visit(14, (1 << (-8 % m)) | (1 << (-10 % m)))


class Budget:
    def __init__(self, routes, steps):
        self.limits = routes, steps
        self.counts = Counter()
        self.routes = self.steps = 0

    def log(self, label, duration, n=1):
        self.counts[label, duration] += n
        self.routes += n
        self.steps += n * duration
        if self.routes > self.limits[0] or self.steps > self.limits[1]:
            raise RuntimeError(('budget', label, self.routes, self.steps))

    def table(self):
        return csv_text('trial ticks count', ((*key, n) for key, n in sorted(self.counts.items())))


class PathResult(NamedTuple):
    drop: int
    loop: tuple
    waits: int
    cyclic_waits: int


def prefix(m, x, skip, budget):
    a, b, c = START, 0, x
    holes = 0
    for t in range(11):
        if not c & BED:
            holes |= 1 << t
        na, nb, act, _, _ = upper(a, b, not (t == 6 and skip))
        c, _, _ = lower(c, m, b == 3)
        a, b = na, nb
    assert holes < 128
    budget.log('prefixS' if skip else 'prefixU', 11)
    return (a, b, c), holes


def follow(m, state, budget, label, intervention='none'):
    """Time is relative to the given state. Death is absorbing for this test."""
    seen, trail = {}, []
    waiting = 0
    a, b, c = state
    for t in range(LIMIT + 1):
        if not c & BED:
            budget.log(label, t)
            return PathResult(t, (), waiting, 0)
        # A one-shot exception has a separate startup state.
        if t or intervention not in ('skip', 'exempt'):
            key = a, b, c
            if key in seen:
                start, past = seen[key]
                budget.log(label, t)
                return PathResult(-1, tuple(trail[start:]), waiting, waiting - past)
            seen[key] = (len(trail), waiting)
            trail.append(key)
        if t == LIMIT:
            raise RuntimeError(('unresolved', m, state, label))
        enabled = intervention != 'ban' and not (t == 0 and intervention == 'skip')
        sweep = b == 3 and intervention != 'cut' and not (t == 0 and intervention == 'exempt')
        a, b, _, _, _ = upper(a, b, enabled)
        c, _, wait = lower(c, m, sweep)
        waiting += wait
    raise AssertionError


def canonical(loop):
    # The upper state at a use on a U cycle is fixed. Rotate to the
    # smallest C at a use and retain the full ordered cycle for comparison.
    _, i = min((c, i) for i, (a, b, c) in enumerate(loop) if upper(a, b, True)[2])
    return loop[i:] + loop[:i]


def absolute(result):
    return result.drop + 11 if result.drop >= 0 else -1


def summary(rows):
    totals = defaultdict(Counter)
    for m, x, r, du, pus, psu, period, waits, repeated in rows:
        ct = totals[m]
        ct['n'] += 1
        ct['U'] += du == -1
        ct['toU'] += pus == -1
        ct['toS'] += psu == -1
        ct['U_and_toS'] += du == psu == -1
        ct['U_no_wait_after'] += du == -1 and waits == 0
        ct['U_loop_wait'] += du == -1 and repeated > 0
        ct['U_no_shim'] += du == -1 and r == 0
        ct['last_loss'] = max(ct['last_loss'], du)
    names = 'n U toU toS U_and_toS U_no_wait_after U_loop_wait U_no_shim last_loss'
    return csv_text('m '+names, ((m, *(totals[m][key] for key in names.split())) for m in range(9,45)))


def make():
    budget = Budget(1_500_000, 100_000_000)
    original, short_list, strict = set(), set(), set()
    with (ROOT/'pairs.csv').open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            key = int(r['m']), int(r['mask'])
            if r['hit3'] == '0' and r['dU'] == '-1':
                original.add(key)
            if (r['hit3'] == '0' and r['pulse'] == 'U' and 11 <= int(r['dS']) <= 15
                    and r['dSc'] == r['dS'] and r['dUc'] == '-1' and r['dFree'] != '-1'):
                short_list.add(key)
            if r['strict'] == '1':
                strict.add(key)
    assert short_list == {(m, x) for m in range(9, 21) for x in candidates(m)}
    cycles, intake = {}, {}
    entrants = Counter()

    def add(m, x, loop, screened):
        wheel = canonical(loop)
        code = m, wheel[0][2]
        assert cycles.setdefault(code, wheel) == wheel
        assert (m, x) not in intake
        intake[m, x] = (int((m, x) in original), int(screened), code[1])
        entrants[code] += 1

    rows = []
    for m in range(9, 45):
        for x in sorted(candidates(m)):
            u, hu = prefix(m, x, False, budget)
            s, hs = prefix(m, x, True, budget)
            assert hu == hs
            # All sixteen shims see the very same prefix until their first
            # hole. Their pin-survival flags are checked simultaneously.
            valid = [r for r in range(16) if not hu >> r]
            budget.log('shim_mask', 0, 16)
            assert valid == list(range(max(0, 16-m), 16))
            assert s[2] != u[2]
            old = follow(m, s, budget, 'S')
            old_cut = follow(m, s, budget, 'Sc', 'cut')
            new_cut = follow(m, u, budget, 'Uc', 'cut')
            assert absolute(old) == absolute(old_cut) == 15 and new_cut.drop == -1
            new = follow(m, u, budget, 'U')
            to_u = follow(m, (*u[:2], s[2]), budget, 'to_U')
            to_s = follow(m, (*s[:2], u[2]), budget, 'to_S')
            assert min([v.drop for v in (new, new_cut, to_s) if v.drop >= 0] or [5]) >= 5
            rows.append((m, x, min(valid), absolute(new), absolute(to_u), absolute(to_s),
                         len(new.loop), new.waits, new.cyclic_waits))
            if new.loop:
                add(m, x, new.loop, True)
    assert strict == set(intake) & original
    for m, x in sorted(original - intake.keys()):
        u, _ = prefix(m, x, False, budget)
        natural = follow(m, u, budget, 'earlier')
        assert natural.loop
        add(m, x, natural.loop, False)
    tests, wheels = [], []
    for (m, seed), loop in sorted(cycles.items()):
        counts = Counter()
        for j, state in enumerate(loop):
            a, b, c = state
            use = upper(a, b, True)[2]
            stop = lower(c, m, b == 3)[2]
            cut = follow(m, state, budget, 'cut', 'cut').drop
            skip = ban = exempt = ''
            counts['cut'] += cut >= 0
            if use:
                skip = follow(m, state, budget, 'skip', 'skip').drop
                ban = follow(m, state, budget, 'ban', 'ban').drop
                counts['uses'] += 1
                counts['skip'] += skip >= 0
                counts['ban'] += ban >= 0
                counts['only_skip'] += skip >= 0 and ban < 0
                counts['only_ban'] += skip < 0 and ban >= 0
            if stop:
                exempt = follow(m, state, budget, 'exempt', 'exempt').drop
                counts['stops'] += 1
                counts['exempt'] += exempt >= 0
            tests.append((m, seed, j, a, b, c, cut, skip, ban, exempt))
        wheels.append((m, seed, entrants[m, seed], len(loop), *(counts[k] for k in
                       'uses stops cut skip ban only_skip only_ban exempt'.split())))
    return {
        'transfers.csv': csv_text('m mask min_shim dU U_gets_S S_gets_U period waits loop_waits', rows),
        'by_length.csv': summary(rows),
        'entrances.csv': csv_text('m mask original screened seed',
                                  ((*key, *v) for key, v in sorted(intake.items()))),
        'wheels.csv': csv_text('m seed entries period uses stops cut skip ban only_skip only_ban exempt', wheels),
        'cuts.csv': csv_text('m seed j a b c cut skip ban exempt', tests),
        'second_cost.csv': budget.table()}


if __name__ == '__main__':
    save(make)
