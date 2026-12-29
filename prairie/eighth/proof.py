"""Check first contact by going backwards, then keep expiry dates instead of lifetimes."""
import csv
from collections import Counter
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
PER_BOARD = 144**2


def rows(name):
    with (HERE/name).open() as f:
        for r in csv.DictReader(f):
            yield {k:int(v) for k,v in r.items()}


def edges(mask, n=6):
    # Reflect the incoming vector geometrically, and label any crossing on the first row.
    dirs = [(1,0),(0,1),(-1,0),(0,-1)]
    go = []
    for cell in range(n*n):
        y, x = divmod(cell,n)
        s = 1 if mask & 1 << cell else -1
        for dx,dy in dirs:
            v = s*dy, s*dx
            col, row = (x+v[0])%n, (y+v[1])%n
            tag = (x if v[0] == 1 else col) if row == y == 0 else -1
            go.append((4*(n*row+col) + dirs.index(v), tag))
    return go


def get_tables(seed):
    rng = Random(seed)
    a = rng.getrandbits(36)
    rng.randrange(144)
    b = rng.getrandbits(36)
    return edges(a), edges(b), edges(b ^ ((1<<36)-1))


def history(table):
    reached, due, opportunities = [], [], []
    for z in range(144):
        expiry = [0]*6
        cells = set()
        contacts = set()
        info = []
        for t in range(1,79):
            phase = (t-1)%6
            cells.add(z//4)
            info.append((z,tuple(expiry)))
            if z//4 == (phase+3)%6:
                contacts.add(t)
            z, edge = table[z]
            if edge != -1:
                expiry[edge] = t+16
        reached.append(cells)
        due.append(info)
        opportunities.append(contacts)
    return reached, due, opportunities


def backward(tables):
    aa, ha, _ = history(tables[0])
    bb, hb, opp = history(tables[1])
    rev = [0]*144
    for i,(dest,_) in enumerate(tables[1]):
        rev[dest] = i
    inverse = [list(range(144))]
    for _ in range(77):
        inverse.append([rev[z] for z in inverse[-1]])
    for a, track in enumerate(ha):
        wet = set()
        passed = set()
        for j,(u,q) in enumerate(track):
            x = j%6
            t = j+1
            if q[x] < t:
                continue
            wet.add(t)
            if x in passed:
                continue
            passed.add(x)
            for z in range(4*((x+3)%6), 4*((x+3)%6)+4):
                b = inverse[j][z]
                if x in bb[b] or (x+1)%6 in bb[b]:
                    continue
                if any(i < t and (i in wet or hb[b][i-1][1][(i-1)%6] >= i) for i in opp[b]):
                    continue
                assert hb[b][j][0] == z
                expiry = [max(l,r)-j for l,r in zip(q,hb[b][j][1])]
                yield a, b, t, x, int(aa[a].isdisjoint(bb[b])), (u,z,expiry)


def check_branch(tables, data, edge, operation):
    u, z, before = data
    expiry = before.copy()
    h = w = 0
    seen, states = {}, []
    for step in range(1,32769):
        x = (edge+step-1)%6
        hit = expiry[x] >= step and z//4 == (x+3)%6
        if operation == 1 and step == 1 or operation == 2 and x == edge and step > 1:
            hit = False
        if step == 1 or operation == 4:
            u, a = tables[0][u]
            if a != -1:
                expiry[a] = step+16
        z, b = tables[2 if hit else 1][z]
        if b != -1 and (operation != 3 or b != edge):
            expiry[b] = step+16
        if expiry[edge] <= step:
            return step, (), -1, 0, 0
        h += hit and x == edge
        w += b == edge
        state = ((x+1)%6, u if operation == 4 else -1, z,
                 tuple(max(0,d-step) for d in expiry))
        if state in seen:
            j, hh, ww = seen[state]
            return 0, frozenset(states[j-1:]), j, h-hh, w-ww
        seen[state] = step, h, w
        states.append(state)
    raise ValueError("unresolved")


def check():
    groups = {(r["seed"],r["apart"]):r for r in rows("first.csv")}
    log = {(r["seed"],r["heavy"],r["light"]):r for r in rows("active.csv")}
    by_id, by_cycle = {}, {}
    n = 0
    for seed in range(340000,340512):
        tab = get_tables(seed)
        count = [Counter(),Counter()]
        observed = set()
        for a,b,t,x,apart,data in backward(tab):
            assert (a,b) not in observed
            observed.add((a,b))
            n += 1
            left, period, prefix, h, w = check_branch(tab,data,x,0)
            miss,mute,dry,stay = [check_branch(tab,data,x,k)[0] for k in range(1,5)]
            strong = not left and h>0 and min(miss,mute,dry)>0
            c = count[apart]
            c['eligible'] += 1
            c['left'] += not left
            c['stayed'] += not stay
            c['both'] += not (left or stay)
            c['rescued'] += not left and stay>0
            c['harmed'] += left>0 and not stay
            c['first'] += not left and miss>0
            c['reverse'] += left>0 and not miss
            c['uses'] += h>0
            c['depends'] += h>0 and mute>0
            c['strong'] += strong
            c['masked'] += strong and stay>0
            if left and miss:
                continue
            r = log.pop((seed,a,b))
            assert [r[k] for k in "hit target apart leave miss mute dry stay".split()] == [
                t, x, apart, left, miss, mute, dry, stay]
            assert [r[k] for k in "prefix period hits coats strong".split()] == [
                prefix, len(period), h, w, strong]
            i = r["ring"]
            if not left:
                label = (seed,x,period)
                assert by_cycle.setdefault(label,i) == i and by_id.setdefault(i,label) == label
            else:
                assert i==0
        for k in range(2):
            row = groups.pop((seed,k))
            assert all(row[field] == count[k][field] for field in set(row)-{'seed','apart'})
    assert not groups and not log and n==219456 and sorted(by_id)==list(range(1,70))
    print(512*PER_BOARD,"starts,",n,"eligible,",len(by_id),"cycles checked independently")


if __name__ == "__main__":
    check()
