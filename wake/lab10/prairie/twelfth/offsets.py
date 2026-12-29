"""Experiment 5. Compare full contact records with unknown initial angles."""
from array import array
from collections import Counter
from csv import DictReader
from functools import lru_cache
from itertools import product
from pathlib import Path
from clamp import Clamp, save, table
from once import grade
from wheel import Wheel, drive

LIMIT = 4096
R = range(8)
D = range(16)
J = range(3)


@lru_cache(maxsize=4096)
def motion(r, h, angle, speed, s):
    """Integrate until one full settled turn. Cached choices have identical pasts."""
    rotor = Wheel(8, r, h)
    rotor.angle = (rotor.angle + angle) % 8
    rotor.rate += speed
    strokes, altered = [], []
    start = h+s if s else 0
    for t in range(start + 16):
        received = drive(t-h)
        if s and t == h+s:
            received *= -1
        if received != drive(t-h):
            altered.append(t)
        strokes.append(rotor.turn(received))
    assert altered == ([h+s] if s else [])
    return array('b', (strokes + strokes[-16:] * (LIMIT//16))[:LIMIT])


def run(r, j, a, b, d, z, flip=True, fast=-1, speed=0, angle=0, trace=None):
    own = motion(r,0,0,0,0)
    phases = [a,b]
    phases.insert(j,d)
    ports = [motion(r,h,z if i == j else (angle if i == fast else 0),
                    speed if i == fast else 0,0) for i,h in enumerate(phases)]
    passive = ports[j]
    tip = Clamp(3)
    slips = []
    s = entry = 0
    for t in range(LIMIT):
        i, k = tip.i, len(tip.links)
        hit = ports[i][t]
        left, lift = tip.pull(own[t], hit)
        if trace is not None:
            trace.append((t, -drive(t) if flip and t == s and s else drive(t), own[t],
                          ports[j][t], i, k, left, hit, int(lift)))
        if not lift:
            slips.append(t)
            entry = t+1
            continue
        if not s:
            s = t+1
            if flip:
                # This is the sole write. No other rotor receives this changed torque.
                own = motion(r,0,0,0,s)
                ports[j] = motion(r,d,z,0,s)
        if t+1 >= max(s+d,s+k,entry)+16:
            wait = None
            if flip and i == j:
                begin = max(s+d,entry)+1
                wait = next((h for h in D if ports[j][begin+h] != passive[begin+h]), -1)
            return (s,i,k,entry,wait), tuple(slips)
    return (s,None,None,None,None), None


def previous():
    for j in J:
        with Path('wheel_mix'+str(j)+'.csv').open() as file:
            for row in DictReader(file):
                yield tuple(int(row[k]) for k in ('r','d','j','a','b')), tuple(
                    int(row[k]) for k in ('s','port','length','entry','replace_wait'))


def pair_rows():
    rows = [['d','z','t','torque','near','true_output','i','k','left','right','lift']]
    for d,z in [(0,0),(2,5)]:
        trace = []
        run(0,2,0,0,d,z,trace=trace)
        rows.extend((d,z,*r) for r in trace)
    return rows


def build(verbose=False):
    check = dict(previous())
    out, counts, sizes = {}, Counter(), Counter()
    groups = [['r','j','a','b','classes','singleton','largest','optimal','cut']]
    for r in R:
        rows = [['j','a','b','d','z','s','port','length','entry','wait',
                 'plain_port','plain_length','class']]
        for j,a,b in product(J,D,D):
            labels = {}
            members = []
            cut = 0
            for d,z in product(D,R):
                data, events = run(r,j,a,b,d,z)
                plain, _ = run(r,j,a,b,d,z,False)
                s,i,k,entry,wait = data
                if z == 0 and data != check.pop((r,d,j,a,b)):
                    raise ValueError('cross-check of aligned rotors')
                bucket = None
                if events is not None:
                    if events not in labels:
                        labels[events] = len(members)
                        members.append(Counter())
                    bucket = labels[events]
                    members[bucket][d] += 1
                else:
                    cut += 1
                rows.append((j,a,b,d,z,*data,*plain[1:3],bucket))
                ok = None if i != j else int((d-k)%2 == 0 and
                    ((1-4*drive(s))*((d-k)//2)-z)%8 == 0)
                counts['angle',z,grade(*plain[1:3],j,d),grade(i,k,j,d),ok] += 1
            hist = [sum(cell.values()) for cell in members]
            sizes.update(hist)
            groups.append((r,j,a,b,len(hist),hist.count(1),max(hist,default=0),
                           sum(max(cell.values()) for cell in members),cut))
        out['phase'+str(r)+'.csv'] = table(rows)
        if verbose:
            print('angle',r,len(out['phase'+str(r)+'.csv']),flush=True)
    assert not check
    out['classes.csv'] = table(groups)
    out['sizes.csv'] = table([['worlds_per_class','classes'],*sorted(sizes.items())])
    drift = {w: [['r','j','fast','c','d','z','s','port','length','entry','wait']]
             for w in (-2,2)}
    for r,j,f,w,c,d,z in product(R,J,J,(-2,2),R,D,R):
        if f == j:
            continue
        data, _ = run(r,j,0,0,d,z,True,f,w,c)
        drift[w].append((r,j,f,c,d,z,*data))
        s,i,k,entry,wait = data
        ok = None if i != j else int((d-k)%2 == 0 and
            ((1-4*drive(s))*((d-k)//2)-z)%8 == 0)
        counts['speed',w,'-',grade(i,k,j,d),ok] += 1
    out['positive.csv'] = table(drift[2])
    out['negative.csv'] = table(drift[-2])
    out['shift.csv'] = table([['group','offset','plain','outcome','relation','count'],
                              *[(*k,v) for k,v in sorted(counts.items())]])
    out['pair.csv'] = table(pair_rows())
    return out


if __name__ == '__main__':
    save(build(True))
