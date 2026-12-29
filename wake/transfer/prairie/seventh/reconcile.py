"""Check the plotted and tabulated events via attenuation and momentum."""
from math import log

A = 0.81
Q = A**(1/16)
ETA = -0.19/log(A)


def compare(x, y, tol=1.1e-9):
    assert abs(float(x)-float(y)) <= tol, (x, y)


def f(x):
    assert -0.375 < x < 0
    return -0.95*x


def j(m, r):
    return 1600*(1-r**m)/(19*m)


def cold_control(pairs):
    # Independent D trajectory including all impulses. Section heights in the
    # table are rounded, so use the prescribed high-precision rerun for BC.
    assert len(pairs) == 100
    for i, row in enumerate(pairs):
        assert (int(row[0]), int(row[1])) == (i+1, 39+24*i)
        if i < 5:
            assert row[2:4] == ['0', '']
        if i == 5:
            speed = 0.15*sum(Q**(22*24*k) for k in range(6))
            site = 3-0.15*sum(j(22, Q**(24*k)) for k in range(1, 6))
            dt = log(1-19*22*site/(1600*speed))/(22*log(Q))
            compare(dt, row[3])
        if i >= 5:
            assert row[4] == row[5] and row[6] == row[7]
        front = 3+0.15*sum(j(18, Q**(24*k)) for k in range(1, i+2))
        probe = front-float(row[8])
        assert 0 < probe < 3
        if i < 5:
            compare(3-0.15*sum(j(22, Q**(24*k)) for k in range(1, i+2)), probe)
    assert sum(int(row[2]) for row in pairs) == 239


def meeting(e, y, phi, d, replay=False):
    """Find first closure in r-space. Also handles the two late witnesses."""
    r = Q**(1-phi)
    w = 1+y-0.95*e
    u = w*A/r**16
    x = e-0.2+(w-u)/0.19
    left = x+(u-d/2)*j(15, r)-1
    right = x+(u+d)*j(18, r)-1
    a, b = (u-d/2)*r**15, (u+d)*r**18
    ref, p = e-0.2+w-1, A*w
    peak = right-left
    for k in (1, 2):
        impulse = f(ref if replay else left)
        a += 1.5*impulse
        assert a > b

        def extra(z):
            return (a*j(15, z)-b*j(18, z))-(right-left)

        if k == 1:
            first = u, peak, impulse, extra(Q)
        if extra(Q) >= 0:
            l, h = Q, 1.
            for _ in range(60):
                mid = (l+h)/2
                if extra(mid) >= 0:
                    l = mid
                else:
                    h = mid
            loss = ((a*l**15-b*l**18)/ETA)**2/3
            # Momentum balance recovers the final position from the
            # rejoined velocity without reconstructing the impact point.
            H = (2*a+b)/3+0.19*(right-left)/24
            new = A*(2*a/l+b*l**2)/3
            assert abs(new-(2*a*l**15+b*l**18)*(Q/l)**16/3) < 1e-12
            end = (2*left+right)/3+(H-new)/0.19-1
            return (*first, k+log(l)/log(Q)-phi, loss), (end, new), k+1
        left += a*j(15, Q)-1
        right += b*j(18, Q)-1
        a, b = a*Q**15, b*Q**18
        step = p+f(ref)
        ref, p = ref+step-1, A*step
    raise ArithmeticError('late closure')


def run(x, p, ticks):
    for _ in range(ticks):
        w = p+f(x)
        x, p = x+w-1, A*w
    return x, p


def tables(events, pairs):
    cold_control(pairs)
    for row in events:
        tau, d, e, y = map(float, row[2:6])
        record, (x, p), used = meeting(e, y, tau, d)
        for actual, label in zip(record, row[6:12]):
            compare(actual, label, 2e-9)
        assert (used == 2) == (row[0] == 'train')
        x, p = run(x, p, 24-used)
        compare((p-A-0.38*(x+0.2))**2+0.6251*(x+0.2)**2, row[-1])
    e, y = map(float, events[0][4:6])
    for row in pairs:
        trace, (x, p), used = meeting(e, y, 0., 0.15)
        compare(trace[1], row[-2])
        compare(trace[4], row[-1])
        x, p = run(x, p, 24-used)
        e, y = x+0.2, p-A


def accounts(data, events):
    assert len(data) == 12
    for r in data:
        key, cycles, close, impulse, work, damage, drag, loss, delta, balance, _ = r
        compare(float(work)+float(damage), float(drag)+float(loss)+float(delta))
        compare(balance, 0.)
        if key == 'intact':
            continue
        target = next(t for t in data if t[:2] == ['intact', cycles])
        if key == 'replay' or cycles == '256':
            compare(impulse, target[3])
        compare(damage, 0.75*(0.15/ETA)**2)
        e, y = map(float, events[0][4:6])
        trace, (x, p), n = meeting(e, y, 0., 0.15, key == 'replay')
        if n <= int(cycles):
            compare(close, trace[4])
            compare(loss, trace[5])
        else:
            compare(close, 0.)
            compare(loss, 0.)
