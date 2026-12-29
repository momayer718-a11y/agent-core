"""First registered census. No random numbers, floating point or timeouts."""
from collections import Counter, defaultdict
from typing import NamedTuple
from junction import BED, LIMIT, PRESS, START, csv_text, lower, save, starts, upper

# U, S, U-cut, S-cut and the lower ring without any crossing.
ROUTES = (('U', False, None), ('S', True, None), ('Uc', False, 11),
          ('Sc', True, 11), ('free', False, 0))
BUDGET = 300_000_000


class Cycle(NamedTuple):
    pre: int
    period: int
    use: int
    a: int
    b: int
    c: int
    waits: int


class Result(NamedTuple):
    drop: int
    cycle: Cycle
    early: int
    swept: int
    uses: int
    bed: tuple


def orbit(m, initial, route, costs, *, donor=None, trace=None, record=False):
    name, skip, cut = route
    a, b, c = START, 0, initial
    seen = {}
    x = y = z = w = v = 0
    drop = -1
    early = swept = uses = 0
    tape = []
    for t in range(LIMIT + 1):
        # Test support before either junction acts. Replaying a donor changes
        # only the input at the pin, never a bead or a junction decision.
        bed = bool(c & BED)
        phase = 0
        if donor is not None:
            lead, period = donor.cycle[:2]
            phase = t if t < lead else lead + (t - lead) % period
            bed = donor.bed[phase]
        if t >= 7 and not bed and drop == -1:
            drop = t
        live = drop == -1
        # The elapsed startup phase is clipped at 11 for every route.
        if t >= 11:
            state = a, b, c, live, phase
            if state in seen:
                t0, v0, x0, y0, z0, w0 = seen[state]
                cycle = Cycle(t0, t-t0, v-v0, x-x0, y-y0, z-z0, w-w0)
                costs[name, t] += 1
                return Result(drop, cycle, early, swept, uses, tuple(tape))
            seen[state] = t, v, x, y, z, w
        if t == LIMIT:
            raise RuntimeError(('unresolved', name, m, initial, t))
        if record:
            tape.append(bed)
        sweep = b == 3 and (cut is None or t < cut)
        na, nb, use, pa, pb = upper(a, b, live and not (skip and t == 6))
        nc, pc, wait = lower(c, m, sweep)
        if t <= 15:
            early |= wait << t
            swept |= int(sweep) << t
            uses |= use << t
        if trace is not None:
            trace.append((m, initial, name, t, a, b, c, int(t < 7), int(bed),
                          int(live), int(a & PRESS == PRESS), use,
                          pa, pb, int(sweep), wait, pc))
        a, b, c = na, nb, nc
        v += use
        x += pa
        y += pb
        z += pc
        w += wait
    raise AssertionError


def classify(m, c, runs):
    u, s, uc, sc, free = runs
    hit = (c >> (m - 3)) & 1
    assert (u.early >> 3) & 1 == (s.early >> 3) & 1 == hit
    assert u.uses & 127 == 64 and s.uses & 127 == 0
    assert u.swept & 32767 == (1 << 3) + (1 << 10)
    assert s.swept & 32767 == (1 << 3) + (1 << 9)
    assert all((r.drop < 0) == bool(r.cycle.use) for r in runs)
    for original, cut in ((u, uc), (s, sc)):
        assert original.early & 2047 == cut.early
        assert min(16, original.drop if original.drop >= 0 else 16) == min(
            16, cut.drop if cut.drop >= 0 else 16)
    active = (u.early >> 10) & 1
    avoided = (s.early >> 9) & 1
    assert active + avoided <= 1
    kept = u.drop < 0
    spared = s.drop < 0
    solo = free.drop < 0
    strict = (not hit and active and not (s.early & 2047)
              and 11 <= s.drop == sc.drop <= 15 and kept and uc.drop < 0
              and u.cycle.use and uc.cycle.use and not solo)
    needed = not hit and 0 <= s.drop <= 15 and kept and uc.drop >= 0
    return (hit, active, avoided, kept, spared, solo, bool(strict), needed)


MEASURES = ('n active avoided both U_only S_only neither strict need_after '
            'U_live_cut_drops U_dead_cut_lives U_live_free_lives '
            'U_only_c_slow U_only_c_equal U_only_c_fast U_only_wait_cycle '
            'S_early_U_live S_early_U_live_cut_live U_early_S_live')


def make():
    costs = Counter()
    cycles = {}
    counts = defaultdict(Counter)
    rows, replay, traces = [], [], []
    chosen = {}
    for m in range(6, 21):
        for c in starts(m):
            runs = [orbit(m, c, r, costs) for r in ROUTES]
            u, s, uc, sc, free = runs
            hit, active, avoided, kept, spared, solo, strict, needed = classify(m, c, runs)
            flags = ['n']
            if active:
                flags.append('active')
            if avoided:
                flags.append('avoided')
            outcome = ('neither', 'S_only', 'U_only', 'both')[2*kept+spared]
            flags.append(outcome)
            if strict:
                flags.append('strict')
            if needed:
                flags.append('need_after')
            if kept and uc.drop >= 0:
                flags.append('U_live_cut_drops')
            if not kept and uc.drop < 0:
                flags.append('U_dead_cut_lives')
            if kept and solo:
                flags.append('U_live_free_lives')
            if kept and not spared:
                diff = u.cycle.c*s.cycle.period - s.cycle.c*u.cycle.period
                flags.append('U_only_c_' + ('equal' if not diff else 'slow' if diff < 0 else 'fast'))
                if u.cycle.waits:
                    flags.append('U_only_wait_cycle')
                if s.drop <= 15:
                    flags.append('S_early_U_live')
                    if uc.drop < 0:
                        flags.append('S_early_U_live_cut_live')
            if spared and 0 <= u.drop <= 15:
                flags.append('U_early_S_live')
            counts[m, c.bit_count(), hit].update(flags)
            pulse = 'U' if active else 'S' if avoided else '-'
            row = [m, c, hit, pulse]
            for r in runs:
                row.extend((r.drop, cycles.setdefault(r.cycle, len(cycles)+1)))
            rows.append(row + [int(strict), int(needed)])
            if not hit:
                for label in ('strict', 'need_after', 'U_early_S_live',
                              'U_only_wait_cycle', 'both', 'neither', 'U_dead_cut_lives'):
                    if label in flags and label not in chosen:
                        chosen[label] = (m, c)
            if strict or needed:
                tapes = [orbit(m, c, ('tape', *r[1:]), costs, record=True) for r in ROUTES[:4]]
                for i in range(4):
                    donor = tapes[i ^ 1]
                    crossed = orbit(m, c, ('replay', *ROUTES[i][1:]), costs, donor=donor)
                    assert crossed.drop == donor.drop
                    replay.append((m, c, ROUTES[i][0], ROUTES[i ^ 1][0], crossed.drop,
                                   *crossed.cycle))
        if sum(t*n for (_, t), n in costs.items()) >= BUDGET:
            raise RuntimeError(('census budget reached', m))
    chosen['empty'] = (6, 0)
    for m, c in sorted(set(chosen.values())):
        for r in ROUTES:
            trail = []
            result = orbit(m, c, r, costs, trace=trail)
            if not c:
                assert result.drop == 7
            traces.extend(trail)
    columns = MEASURES.split()
    steps = sum(t*n for (_, t), n in costs.items())
    assert steps <= BUDGET and len(rows)*4 <= 200_000
    return {
        'pairs.csv': csv_text('m mask hit3 pulse dU U dS S dUc Uc dSc Sc dFree free strict need', rows),
        'orbits.csv': csv_text('id pre period use a b c waits', ((i, *cy) for cy, i in cycles.items())),
        'layers.csv': csv_text('m k hit3 '+MEASURES,
                               ((*key, *(ct[col] for col in columns)) for key, ct in sorted(counts.items()))),
        'replay.csv': csv_text('m mask body support drop pre period use a b c waits', replay),
        'witnesses.csv': csv_text('reason m mask', ((key, *v) for key, v in chosen.items())),
        'history.csv': csv_text('m mask route t a b c shim bed live pressed use passA passB sweep stop passC', traces),
        'first_cost.csv': csv_text('route ticks count', ((*key, n) for key, n in sorted(costs.items())))}


if __name__ == '__main__':
    save(make)
