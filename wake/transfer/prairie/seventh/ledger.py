"""Clock-aligned matched comparison. Run as a script to write balance.csv."""
from math import fsum

from events import ETA, LAMBDA, CL, CR, coast, field, start
from threshold import write

CASES = ('intact', 'live', 'replay')
HEAD = ('case', 'cycles', 'rejoin', 'field_impulse', 'field_work', 'shock_work',
        'drag_heat', 'impact_loss', 'delta_K', 'residual', 'work_to_D')


def reference(length):
    _, x, v = start()
    for _ in range(length):
        kick = field(x)
        yield kick
        x, v = coast(x, v+kick, LAMBDA, 1)
        x -= 1


def experiment(case, kicks, record=None):
    _, x, v = start()
    k0 = 1.5*v*v
    impact, shock, rejoin = 0., 0., 0.
    impulses, work, heat, transfer = [], [], [], []
    joined = True
    for j, original in enumerate(kicks):
        kick = original if case == 'replay' else field(x)
        force = 3*kick
        mass = 3 if joined else 2
        impulses.append(force)
        increment = force*(v+force/(2*mass))
        work.append(increment)
        if joined:
            transfer.append(increment/3)
        v += force/mass
        if j == 0 and case != 'intact':
            impulse = 0.15/ETA
            shock = 0.75*impulse**2
            z, u = x, v+impulse
            v -= impulse/2
            joined = False
        used = 0.
        if not joined:
            def gap(t):
                return coast(z, u, CR, t)[0]-coast(x, v, CL, t)[0]

            hit = gap(1.) <= 0
            if hit:
                a, b = 0., 1.
                for _ in range(60):
                    mid = (a+b)/2
                    if gap(mid) <= 0:
                        b = mid
                    else:
                        a = mid
                used = b
            else:
                used = 1.
            x, left = coast(x, v, CL, used)
            z, right = coast(z, u, CR, used)
            heat.append(v*v-left*left+(u*u-right*right)/2)
            if hit:
                joined = True
                rejoin = j+used
                assert abs(x-z) < 1e-12
                impact = (left-right)**2/3
                v = (2*left+right)/3
                transfer.append((v*v-right*right)/2)
            else:
                v, u = left, right
                z -= 1
        if joined:
            x, end = coast(x, v, LAMBDA, 1-used)
            heat.append(1.5*(v*v-end*end))
            transfer.append((v*v-end*end)/16)
            v = end
        x -= 1
        if record is not None:
            record.append((j, force, increment, x, 0. if joined else z-x))
        if j+1 in (2, 3, 24, 256):
            dk = (1.5*v*v if joined else v*v+u*u/2)-k0
            balance = fsum(work)+shock-fsum(heat)-impact-dk
            assert abs(balance) < 2e-12
            yield (case, j+1, rejoin, fsum(impulses), fsum(work), shock,
                   fsum(heat), impact, dk, balance, fsum(transfer))


def balances():
    kicks = list(reference(256))
    for key in CASES:
        yield from experiment(key, kicks)


if __name__ == '__main__':
    data = list(balances())
    write('balance.csv', HEAD, ((key, n, *(f'{x:.10f}' for x in vs))
                                for key, n, *vs in data))
    print(len(data), 'balance rows')
