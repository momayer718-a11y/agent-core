"""Independent lab-frame integration by changes of acceleration.
Specified branches also allow polynomial continuation off a physical triangle.
"""
from fractions import Fraction as Q
from functools import cache

H = Q(1, 4)


def branch(d, s, f):
    if d*(s+2*f) <= 1:
        return 'short'
    return 'locked' if 3*d*s >= 1 else 'partial'


@cache
def integrate(d, s, f, mode):
    k, end = s+2*f, d+H
    if mode == 'short':
        t = end/(1+k*H)
        r = flat = t
        brake_speed = (end-r)/H
        v_to_t = d-(end-t)**2/(2*H)
    else:
        t, r = 1/k, d
        flat = 1/(3*s) if mode == 'locked' else d
        brake_speed = Q(1)
        v_to_t = t-H/2
    fast_r = (brake_speed-s*flat)/2
    # z is the slow slider's switch to braking. c is its acceleration time.
    z = r + (brake_speed-2*s*flat-fast_r)/(4+2*s-f)
    c = flat if mode == 'locked' else z
    stop = z+c
    last = (2*(fast_r+f*r)+s*stop)/k
    if s <= f and mode == branch(d, s, f):
        assert H <= t <= flat <= r <= z <= end <= last <= stop <= end+6
    # Twice the integral of u_fast up to z and stop, from slope jumps.
    def early(x):
        return f*x*x-(f+s/2)*(x-t)**2+s*(x-flat)**2/2-f*(x-r)**2

    fast = (early(stop)+(f+s/2)*(stop-last)**2)/2
    slow = s*z*c
    nf = v_to_t-k*t*t/2
    ns = d-(end-z)**2/(2*H)-s*c*(2*z-c)-early(z)/2
    return ((ns, ns+2*slow+fast-d), (nf, nf+slow+2*fast-d))
