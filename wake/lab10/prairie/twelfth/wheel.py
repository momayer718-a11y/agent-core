"""Experiment 4. The input torque differs on one step, the wheel carries the effect."""
from collections import Counter
from itertools import product
from clamp import Clamp, save, table
from once import grade


def settings():
    for n in range(2, 17):
        for r, d, j in product(range(n), range(4*n), range(3)):
            yield 'sync', n, r, d, j, d, d
    for r, d, j, a, b in product(range(8), range(16), range(3), range(16), range(16)):
        yield 'mixed', 8, r, d, j, a, b


def drive(t):
    return 1 if t % 2 == 0 else -1


class Wheel:
    def __init__(self, n, r, lag):
        self.n = n
        t = -1 - lag
        self.rate = int(t % 2 == 0)
        self.angle = (r + t//2 + 1) % n

    def turn(self, torque):
        self.rate += torque
        self.angle = (self.angle + self.rate) % self.n
        return 1 if 2*self.angle < self.n else -1


def run(n, r, d, j, a, b, flip, trace=None):
    delays = [a,b]
    delays.insert(j,d)
    tip = Clamp(3)
    wheel = Wheel(n,r,0)
    receivers = [Wheel(n,r,h) for h in delays]
    undisturbed = Wheel(n,r,d)
    torque = []
    local = []
    wire_delta = []
    visible = replace = -1
    contact_delta = None
    s = None
    entry = 0
    for t in range(3*(d+2)*(2*n+2)+2*d+6*n+20):
        i, k = tip.i, len(tip.links)
        command = -drive(t) if flip and t == s else drive(t)
        torque.append(command)
        out = wheel.turn(command)
        local.append(out)
        v = []
        for pos, (h, rotor) in enumerate(zip(delays, receivers)):
            normal = drive(t-h)
            applied = torque[t-h] if pos == j and t >= h else normal
            if applied != normal:
                wire_delta.append((pos,t))
            v.append(rotor.turn(applied))
        shadow = undisturbed.turn(drive(t-d))
        u, lift = tip.pull(out, v[i])
        assert u == local[t-k] and k <= min(d,t)
        if trace is not None:
            trace.append((t,command,out,*v,shadow,i,k,u,int(lift)))
        if lift and s is None:
            s = t+1
        if visible == -1 and v[j] != shadow:
            visible = t - s - d
        if i == j and v[j] != shadow and contact_delta is None:
            contact_delta = t
        if not lift:
            entry = t+1
            continue
        exact = (i,k) == (j,d)
        initial = max(entry, s+d)
        if flip and exact and t > initial and replace == -1 and abs(u+shadow) < 2:
            replace = t - initial - 1
        # Collect the full pair of delayed traces even for immediate correct grips.
        if t < initial+2*n:
            continue
        assert wire_delta == ([(j,s+d)] if flip else [])
        assert [h for h,c in enumerate(torque) if c != drive(h)] == ([s] if flip else [])
        early = int(contact_delta is not None and contact_delta <= entry)
        return (s,i,k,entry,grade(i,k,j,d),visible,
                replace if flip and exact else None,early)
    return s,None,None,None,'cut',None,None,None


def build():
    fields = ['s','port','length','entry','outcome','visible','replace_wait','seen_by_entry']
    keys = ['N','r','d','j','a','b',*fields]
    rows = {'sync': [[*keys,*('plain_'+f for f in fields[:5])]]}
    for j in range(3):
        rows['mix'+str(j)] = [keys]
    results, times = Counter(), Counter()
    for group, *case in settings():
        n, r, d, j, a, b = case
        tilted = run(*case, True)
        row = case + list(tilted)
        if group == 'sync':
            plain = run(*case, False)
            assert tilted[0] == plain[0]
            row.extend(plain[:5])
            rows['sync'].append(row)
            old = plain[4]
        else:
            rows['mix'+str(j)].append(row)
            old = '-'
        results[group,n,d//(2*n),old,tilted[4]] += 1
        times[group,n,d//(2*n),tilted[4],*tilted[5:]] += 1
    out = {'wheel_'+key+'.csv': table(data) for key,data in rows.items()}
    out['wheels.csv'] = table([['group','N','delay_band','plain','new','count'],
                               *[(*k,v) for k,v in sorted(results.items())]])
    out['visibility.csv'] = table([['group','N','delay_band',*fields[4:],'count'],
                                   *[(*k,v) for k,v in sorted(times.items())]])
    return out


if __name__ == '__main__':
    save(build())
