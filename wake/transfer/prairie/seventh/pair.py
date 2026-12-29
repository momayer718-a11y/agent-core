"""One hundred matched disturbances. Decimal trace is illustrative.
The infinite cold-start statement is certified separately in guard.py.
"""
from decimal import Decimal as D, localcontext
from time import process_time

from events import encounter, follow, norm2, start
from threshold import write

BLOW = D('0.15')


def drift(x, u, k, r):
    a = r**k
    return x+u*1600*(1-a)/(19*k), u*a


def tick(state, q, shock, iterations):
    x, y, b, c = state
    assert abs(x) < D('.375')
    b -= D('2.85')*x
    if x == y and b > c:
        b = c = (b+c)/2
    if shock:
        c -= BLOW
        if x == y and b > c:
            b = c = (b+c)/2
    if x == y and b == c and b >= 0:
        z, v = drift(x, b, 15, q)
        return (z, z, v, v), None

    def gap(r):
        return drift(y, c, 22, r)[0]-drift(x, b, 8, r)[0]

    lo, hi = q, D(1)
    if c < b < 0:
        lo = max(q, (b/c)**(D(1)/14))
    if gap(lo) > 0:
        z, v = drift(x, b, 8, q)
        w, u = drift(y, c, 22, q)
        return (z, w, v, u), None
    for _ in range(iterations):
        m = (lo+hi)/2
        if m == lo or m == hi:
            break
        if gap(m) > 0:
            hi = m
        else:
            lo = m
    pos, v = drift(x, b, 8, lo)
    _, u = drift(y, c, 22, lo)
    speed = (v+u)/2
    elapsed = lo.ln()/q.ln()
    if speed < 0:
        z, v = drift(pos, speed, 8, q/lo)
        w, u = drift(pos, speed, 22, q/lo)
        return (z, w, v, u), elapsed
    z, v = drift(pos, speed, 15, q/lo)
    return (z, z, v, v), elapsed


def pairs(precision):
    result = []
    with localcontext() as ctx:
        ctx.prec = precision
        q = D('.9').sqrt().sqrt().sqrt()
        state = D(0), D(3), D(0), D(0)
        front, velocity = D(3), D(0)
        n, x, v = start()
        for j in range(100):
            times = []
            for i in range(24):
                if i == 0:
                    velocity += BLOW
                state, hit = tick(state, q, not i, 4*precision)
                front, velocity = drift(front, velocity, 18, q)
                if hit is not None:
                    times.append(i+hit)
                assert state[0] <= state[1] < front
                if i == 3:
                    section = state
            assert norm2(x, v) <= 0.0001
            k, x, v, values = encounter(x, v, 0., 0.15)
            assert k == 2
            x, v = follow(x, v, 24-k)
            result.append((j+1, n+24*j, len(times),
                           '' if not times else f'{times[0]:.9f}',
                           *(f'{t:.9f}' for t in section), f'{front-state[1]:.9f}',
                           f'{values[1]:.9f}', f'{values[4]:.9f}'))
    return result


HEADER = ('blow', 'clock', 'cold_BC_hits', 'first_BC_delay', 'cold_xB_4', 'cold_xC_4',
          'cold_pB_4', 'cold_pC_4', 'cold_CD_gap_24', 'live_CD_peak', 'live_duration')


if __name__ == '__main__':
    started = process_time()
    data = pairs(100)
    assert data == pairs(150)
    write('pair.csv', HEADER, data)
    print('first BC encounter', data[5])
    print('last', data[-1])
    print('CPU', process_time()-started)
