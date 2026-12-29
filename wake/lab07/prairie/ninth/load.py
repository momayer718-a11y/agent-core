"""Miss one day in every qualifying history of the original diamond."""
from collections import Counter, namedtuple
from itertools import product

A = ((4,), (0, 1), (2, 3))
B = ((0, 2), (1, 3), (0, 4, 3), (1, 4, 2))
NAME = 'LRPQ'
Lab = namedtuple('Lab', 'H q r')
Run = namedtuple('Run', 'states moves mu')
NONE = 10000


def tsv(header, rows):
    return '\t'.join(header.split())+'\n'+''.join('\t'.join(map(str, row))+'\n' for row in rows)


def fees(lab, h, paths, flat=False):
    w = [(r+(1 if flat else v)) if v else NONE for r, v in zip(lab.r, h)]
    return [sum(w[e] for e in p) for p in paths]


def day(lab, h, paths):
    return tuple(min(lab.H, v-1+lab.q*sum(j in p for p in paths)) if v else 0
                 for j, v in enumerate(h))


def run(lab, h, both=False, flat=False, replay=None):
    seen, moves = {}, []
    while True:
        phase = len(moves) % len(replay) if replay else 0
        if (h, phase) in seen:
            mu = seen[h, phase]
            break
        seen[h, phase] = len(moves)
        if both:
            ca = fees(lab, h, A)
            if ca.index(min(ca)) != 0:
                return None
        cb = fees(lab, h, B, flat)
        j = replay[phase] if replay else cb.index(min(cb))
        if cb[j] >= NONE:
            if replay:
                return None
            j = -1
        if both and j not in (0, 1):
            return None
        moves.append(j)
        paths = ([A[0]] if both else [])+([B[j]] if j >= 0 else [])
        h = day(lab, h, paths)
    assert len(seen) <= (lab.H+1)**5*(len(replay) if replay else 1)
    return Run([s for s, i in seen], moves, mu)


def takeover(lab, tr):
    loop, seq = tr.states[tr.mu:], tr.moves[tr.mu:]
    if not loop[0][4] or min(seq) >= 2 or max(seq) < 2:
        return False
    prices = {h[4] for h in loop}
    for h in loop:
        a, b, c, d = fees(lab, h, B)
        margin = min(a, b)-min(c, d)
        if any(margin*(margin+h[4]-z) < 0 for z in prices):
            return True
    return False


def histories():
    admit, withdrawals, hits = 0, 0, 0
    domain = product(range(2,9), range(1,6), *([range(5)]*4))
    for i, (H, q, a, b, c, d) in enumerate(domain, 1):
        lab = Lab(H, q, (a,b,c,d,0))
        pre = run(lab, (H,)*5, both=True)
        if pre is None:
            continue
        admit += 1
        for j, z in enumerate(pre.states[pre.mu:]):
            withdrawals += 1
            tr = run(lab, z)
            if takeover(lab, tr):
                hits += 1
                yield i, j, lab, tr
    assert (i, admit, withdrawals, hits) == (21875, 20151, 42120, 1744)


def strength(h):
    a, b, c, d, x = h
    return x, min(a,b), min(c,d)


def usable(h, k):
    return {c for c,v in zip('XUD', strength(h)) if v >= k}


def assess(tr, k):
    ok = [max(strength(z)) >= k for z in tr.states]
    first = next((i for i,y in enumerate(ok,1) if y), 0)
    stable = (1+max((i for i,y in enumerate(ok,1) if not y), default=0)
              if all(ok[tr.mu:]) else 0)
    if ok[0]:
        kind = 'H' if all(ok) else 'D'
    else:
        kind = 'R' if stable else 'F' if first else 'N'
    return kind, first, stable


def encode(tr):
    s = ''.join(NAME[j] if j >= 0 else '-' for j in tr.moves)
    return s[:tr.mu]+'|'+s[tr.mu:]


def probe(lab, h):
    a, b = fees(lab, h, B), fees(lab, h, B, True)
    return min(a) < NONE and a.count(min(a)) == b.count(min(b)) == 1 and (
        a.index(min(a)) != b.index(min(b)))


def label(s):
    return ''.join(sorted(s)) or '-'


STEPS = 'eligible H D N F R switch from_x virgin breached strict flat_fail viable replay_fail strong flat_wins'


def trial(idx, j, lab, tr, phase):
    loop = tr.states[tr.mu:]
    normal = tr.moves[tr.mu:]
    h = loop[phase]
    missed = day(lab, h, [])
    actual = run(lab, missed)
    flat = run(lab, missed, flat=True)
    floor = min(max(strength(z)) for z in tr.states)
    k = max(strength(h))
    assert max(strength(missed)) == k-1
    marks = []
    for demand in range(1, lab.H+1):
        marks.append(assess(actual, demand)[0] if demand <= floor else '.')
    key = (idx,j,phase,''.join(map(str,h)),''.join(marks),encode(actual),encode(flat))
    if k > floor:
        return key+('.',)*10, []
    code, first, stable = assess(actual, k)
    assert code in 'NFR'
    comp = assess(flat, k)[2]
    replay = []
    for p in range(len(normal)):
        m = (phase+p) % len(normal)
        z = run(lab, missed, replay=normal[m:]+normal[:m])
        replay.append(assess(z, k)[0] if z else 'B')
    prev = usable(h,k)
    after = usable(actual.states[stable-1], k) if stable else set()
    new = after-set.union(*(usable(z,k) for z in loop))
    end = stable-1 if stable else len(actual.states)
    strict = next((d for d,z in enumerate(actual.states[:end],1) if probe(lab,z)),0)
    switched = bool(stable and not prev & after)
    broken = not actual.states[-1][4]
    possible = any(t != 'B' for t in replay)
    replay_fail = 'R' not in replay
    strong = switched and strict and not comp and possible and replay_fail
    cues = dict(switch=switched, from_x=switched and prev == {'X'}, virgin=bool(new),
                breached=broken, strict=bool(strict), flat_fail=not comp, viable=possible,
                replay_fail=replay_fail, strong=bool(strong), flat_wins=comp and not stable)
    return key+(k, label(prev), first, stable, label(after), label(new),
                strict, comp, ''.join(replay), int(broken)), [c for c in cues if cues[c]]


def tables():
    takes, events, totals = [], [], {}
    for spec in histories():
        idx, j, lab, tr = spec
        floor = min(max(strength(z)) for z in tr.states)
        takes.append((idx,j,lab.H,lab.q,*lab.r[:4],''.join(map(str,tr.states[0])),
                      encode(tr),floor))
        for phase in range(len(tr.states)-tr.mu):
            row, flags = trial(*spec,phase)
            events.append(row)
            for k,code in enumerate(row[4], 1):
                tags = [str(k),'all']+(['half'] if k == (lab.H+1)//2 else [])
                for tag in tags:
                    t = totals.setdefault(tag,Counter())
                    t['tested'] += 1
                    if code != '.':
                        t.update(['eligible',code])
                    if code in 'NFR':
                        t.update(flags)
    keys = ('tested '+STEPS).split()
    counts = [(k, *(totals[k][s] for s in keys)) for k in ['all','half']+list('12345678')]
    return {'takes.tsv':tsv('id cut H q a b c d start normal floor',takes),
            'miss.tsv':tsv('id cut phase eve grades actual flat k prior first stable restored new probe flat_at replay x_gone',events),
            'loads.tsv':tsv('k '+' '.join(keys),counts)}
