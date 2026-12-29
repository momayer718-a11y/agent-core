"""Physical-time illustration. Binary64 numbers never decide continuous claims."""
from math import exp, expm1, log, floor
from fractions import Fraction as F

from launch import A, K, catch, phase, pulse
from threshold import write

LAMBDA = -log(0.81)
ETA = 0.19/LAMBDA
CL, CR = 15*LAMBDA/16, 18*LAMBDA/16


def start(s=F('0.41842'), g=F(3)):
    """Exact state before field pulse 33, relative to the nearest cell."""
    n, x, p = catch(s, g)
    for _ in range(32):
        f = pulse(x)
        assert f >= 0
        w = p+f
        x, p = x+w, A*w
    return n+32, float(phase(x)), float(p)/ETA


def field(x):
    z = x-floor(x+0.5)
    impulse = max(-0.95*z, 2.85*(z-0.5)) if z > 0 else min(-0.95*z, 2.85*(z+0.5))
    assert impulse > 0
    return impulse/ETA


def coast(x, v, c, duration):
    return x-v*expm1(-c*duration)/c, v*exp(-c*duration)


def norm2(x, v):
    e = x+0.2
    return (ETA*v-0.81-0.38*e)**2+0.6251*e*e


def encounter(x, v, tau, d):
    """Split, follow two groups until impact, continue to the next field time."""
    site, common = coast(x, v+field(x), LAMBDA, tau)
    speed = common*ETA
    xl, vl = coast(site, common-d/(2*ETA), CL, 1-tau)
    xr, vr = coast(site, common+d/ETA, CR, 1-tau)
    assert xl < xr and vl < vr
    gap = xr-xl
    at_two = None
    first = field(xl)
    for tick in range(1, 4):
        vl += 1.5*field(xl)
        assert vl > vr > 0

        def clearance(t):
            return coast(xl, vl, CL, t)[0]-coast(xr, vr, CR, t)[0]

        if tick == 1:
            at_two = clearance(1.0)
        if clearance(1.0) < 0:
            xl, vl = coast(xl, vl, CL, 1.0)
            xr, vr = coast(xr, vr, CR, 1.0)
            continue
        a, b = 0., 1.
        for _ in range(60):
            mid = (a+b)/2
            if clearance(mid) >= 0:
                b = mid
            else:
                a = mid
        pos, ul = coast(xl, vl, CL, b)
        pos_r, ur = coast(xr, vr, CR, b)
        assert abs(pos-pos_r) < 1e-12
        merged = (2*ul+ur)/3
        end, speed_end = coast(pos, merged, LAMBDA, 1-b)
        loss = (ul-ur)**2/3
        return (tick+1, end-(tick+1), speed_end,
                (speed, gap, first*ETA, at_two, tick+b-tau, loss))
    raise ArithmeticError('outside illustrated range')


def follow(x, v, count):
    for _ in range(count):
        x, v = coast(x, v+field(x), LAMBDA, 1.0)
        x -= 1
    return x, v


HEADER = ('case', 'clock', 'phase', 'd', 'initial_e', 'initial_y', 'at_shock_p',
          'first_gap', 'next_kick', 'free_slack', 'duration', 'loss', 'E24')


def sample():
    n, x, v = start()
    for j in range(16):
        # Every 24+3/8 periods, independent of the trajectory.
        tau = (3*j % 8)/8
        d = (0.15, 0.13, 0.14, 0.145, 0.15)[j % 5]
        assert norm2(x, v) <= 0.0001
        k, xt, vt, info = encounter(x, v, tau, d)
        assert k == 2
        z, u = follow(xt, vt, 24-k)
        yield 'train', n, tau, d, x+0.2, ETA*v-0.81, *info, norm2(z, u)
        extra = (3*j % 8 + 3)//8
        n += 24+extra
        x, v = follow(z, u, extra)
    for label, (n, x, v), d in [
        ('ellipse', (0, 0.00647-0.2, (0.81+0.01104)/ETA), 0.168),
        ('weak', start(), 0.18),
    ]:
        k, xt, vt, info = encounter(x, v, 0., d)
        assert k == 3
        z, u = follow(xt, vt, 24-k)
        yield label, n, 0., d, x+0.2, ETA*v-0.81, *info, norm2(z, u)


if __name__ == '__main__':
    data = list(sample())
    write('events.csv', HEADER, ((name, n, *(f'{v:.10f}' for v in vs))
                                for name, n, *vs in data))
    print(len(data), 'events')
