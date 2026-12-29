"""Event-driven relative motion. All times and lengths are exact rationals."""
from fractions import Fraction as F
from typing import NamedTuple

N = F(9)


class Trace(NamedTuple):
    path: list
    start: int
    end: F

    def loop(self):
        return self.path[self.start:]

    def period(self):
        return self.end-self.path[self.start][0] if self.loop() else F(0)

    def cast(self):
        mask = 0
        for t, state, hits in self.loop():
            mask |= hits
        return mask

    def life(self):
        return -1 if self.loop() else self.end


def next_event(state, full=False):
    # State just after the last event. ttl includes two units of grace.
    ttl, beads = state
    car = 4 if ttl > 2 or full else 2
    dt = ttl-2 if ttl > 2 else ttl
    velocities = []
    for gap, brake, transient in beads:
        v = 2 if transient else 3 if brake else 4
        velocities.append(v-car)
        if brake:
            dt = min(dt, brake)
        if transient:
            dt = min(dt, transient)
        if v != car:
            dist = (gap if car > v else -gap) % N
            dt = min(dt, (dist or N)/abs(car-v))
    if dt <= 0:
        raise RuntimeError('event did not advance')
    arrivals = []
    hits = 0
    for j, ((gap, brake, transient), v) in enumerate(zip(beads, velocities)):
        new = (gap+v*dt) % N
        if new == 0 and v:
            hits |= 1 << j
        arrivals.append((new, max(0, brake-dt), max(0, transient-dt)))
    return dt, (ttl-dt, tuple(arrivals)), hits


def engage(incoming, hits, startup=0):
    ttl, beads = incoming
    if not hits:
        return incoming
    return F(8), tuple((gap, F(15), burst if brake else startup)
                        if hits & (1 << i) else (gap, brake, burst)
                        for i, (gap, brake, burst) in enumerate(beads))


def walk(state, startup=0, full=False):
    seen, path = {}, []
    now = F(0)
    while state[0]:
        if state in seen:
            return Trace(path, seen[state], now)
        if len(path) == 100000:
            raise RuntimeError(('event cutoff', path[0]))
        seen[state] = len(path)
        dt, pre, hits = next_event(state, full)
        path.append((now, state, hits))  # hits belong to the outgoing interval
        state = engage(pre, hits, startup)
        now += dt
    return Trace(path, len(path), now)


def initial(x, y):
    return F(8), ((F(0), F(15), 0), (N-2*x, 0, 0), (N-2*y, 0, 0))


def third_contact(start, startup=0):
    state, t, seen = start, F(0), []
    for _ in range(100000):
        if not state[0]:
            break
        dt, pre, hits = next_event(state)
        t += dt
        if hits & 2:
            seen.append(t)
            if len(seen) == 3:
                return seen, engage(pre, hits & ~2, startup)
        state = engage(pre, hits, startup)
    raise RuntimeError('third contact missing')


def q(value):
    scaled = F(value)*4
    if scaled.denominator != 1:
        raise ValueError(value)
    return int(scaled)


def lifetime(trace):
    return -1 if trace.period() else q(trace.end)


def intervals(trace):
    c = trace.loop()
    times = [c[i+1][0] if i+1 < len(c) else trace.end
             for i, (_, _, hits) in enumerate(c) if hits]
    if not times:
        return (0, 0)
    gaps = [t-times[i-1]+(trace.period() if i == 0 else 0) for i, t in enumerate(times)]
    return q(min(gaps)), q(max(gaps))


def initial_check(x, y, startup=0):
    ttl, lanes = initial(x, y)
    # B would next reach the car four time units later.
    prior = walk((ttl, lanes+((F(4), F(10), 0),)), startup)
    assert prior.start == 0 and prior.period() == 9 and prior.cast() == 9
    uncut = walk((ttl, lanes), startup)
    ok = (uncut.cast() == 3 and not any(bits & 4 for _, _, bits in uncut.path))
    return uncut, ok


def challenge(x, y, startup=0):
    times, state = third_contact(initial(x, y), startup)
    ttl, lanes = state
    assert lanes[2][1] == 0
    miss = walk(state, startup)
    without = walk((ttl, lanes[:2]), startup)
    reset = walk((ttl, lanes[:2]+((N-2*y, 0, 0),)), startup)
    fast = walk(state, startup, True)
    strict = int(miss.cast() == 5 and not without.period() and not reset.period())
    return (*map(q, times), q(ttl), q((-lanes[2][0]) % N), lifetime(miss),
            miss.cast(), q(miss.period()), *intervals(miss),
            lifetime(without), without.cast(), lifetime(reset), reset.cast(),
            lifetime(fast), fast.cast(), strict)


POOL = 'x,y,ordinary_life,ordinary_cast,ordinary_period,short,long,eligible'
FAULT = ('x,y,first,second,miss,ttl,Y_behind,life,cast,period,short,long,'
         'no_Y,no_Y_cast,reset,reset_cast,full,full_cast,strict')


def sweep():
    ordinary, fault = [], []
    for i in range(1, 18):
        for j in range(i+1, 18):
            x, y = F(i, 4), F(j, 4)
            u, good = initial_check(x, y)
            ordinary.append((i, j, lifetime(u), u.cast(), q(u.period()),
                             *intervals(u), int(good)))
            if good:
                fault.append((i, j, *challenge(x, y)))
    return [('continuous', POOL, ordinary), ('slip', FAULT, fault)]


if __name__ == '__main__':
    from collections import Counter
    from ring import write
    tables = sweep()
    write(tables)
    print(Counter((r[8], r[13], r[15], r[17], r[18]) for r in tables[-1][2]))
