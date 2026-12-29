"""Check the fixed gates and interval tests using the absolute-date implementation."""
from collections import defaultdict
from itertools import product
from audit import Field, norm, signal, indexed, rows, stamp, BLANK


def changed(f, s, mask):
    n = f.advance(s, mask=mask)[0]
    return n[1] != f.advance(s)[0][1]


def fixed(f, group, conflicts):
    n = len(f.old)
    i = group[0]['phase']
    start = f.advance(f.at(i), skip=f.target)[0]
    p, c = f.follow(start)
    checks = defaultdict(dict)
    sequence = [(t, f.at(i+t)) for t in range(1-n,1)]+list(enumerate(p+c,1))
    for t, s in sequence:
        x = s[0]%6
        if x == f.target or s[1]//4 != (x+3)%6:
            continue
        for d in (-1, s[1]%4):
            checks[x,d].setdefault(signal(s),t)
    witnesses = {(x,d,v[False],v[True]) for (x,d),v in checks.items() if len(v)==2}
    assert witnesses == {tuple(r.values())[-4:] for r in conflicts}
    masks = set()
    for r in group:
        m = r['mask']
        assert m[f.target] == 'r' and not set(m)-set('01r')
        assert (r['kind'], m.count('r')) in (('all',1), ('single',5))
        masks.add(m)
        first = next((t for t, s in sequence if changed(f, s, m)), '')
        assert r['firstbad'] == first
        if first != '' and first <= 0:
            assert r['keep'] == r['exact'] == r['functional'] == 0 and r['result'] == '-'
            continue
        assert r['keep'] == 1
        pre, ring = f.follow(start, mask=m)
        assert r['exact'] == int((pre,ring) == (p,c))
        code = f.kind(ring, mask=m)[0]
        dry, wet, _, novel = f.summarize(i, pre, ring)
        assert (r['result'], r['dry'], r['wet'], r['novel']) == (code,dry,wet,novel)
        assert r['functional'] == int(code == 'R' and novel >= 0)
        assert r['same'] == int(f.canonical(ring) == f.old)
    assert len(masks) == 42


def timeline(f, sample, rows):
    i = sample['phase']
    e = sample['edge']
    # Replay all five scenarios from the healthy state, not from the row being checked.
    scenarios = defaultdict(list)
    for r in rows:
        scenarios[r['case']].append(r)
    assert set(scenarios) == {'normal', 'fault', 'less', 'both', 'gate'}
    for case, group in scenarios.items():
        v = f.at(i-12)
        gate = case == 'gate'
        assert len(group) == 97
        for t, r in enumerate(group, -12):
            skip = -1
            if t == -12 and case in ('less','both'):
                skip = e
            if t == 0 and case in ('both','fault','gate'):
                skip = f.target
            allow = t <= 0 or not gate or signal(f.at(i+t))
            ns, edge = f.advance(v, allow, skip=skip)
            if t > 0 and edge == f.target:
                gate = False
            x, z, q = norm(v)
            expected = (t,x,z//4,z%4,*q,int(z//4 == (x+3)%6),int(signal(v) and allow),
                        ns[1]//4,ns[1]%4,edge,norm(ns)[2][f.target])
            assert tuple(r.values())[8:] == expected
            v = ns


def intervals(f, m, gaps, grid):
    i, edge, target = m['phase'], m['edge'], f.target
    second = (target-1)%6
    start = f.at(i-12)
    ref = []
    s = start
    for t in range(-12, 120):
        s, label = f.advance(s, skip=target if t == 0 else -1)
        if t >= 0:
            ref.append(s)
    assert len(gaps) == 61 and len(grid) == 57**2
    assert {(r['A'],r['B']) for r in grid} == set(product(range(57),repeat=2))
    for r in gaps+grid:
        trace = []
        s = start
        if 'cut' in r:
            j = r['cut']
            trace = ref[:j]+[(*ref[j][:2],BLANK)]
        else:
            assert r['expected'] == int(21<=r['A']<=44 and 20<=r['B']<=43)
            for t in range(-12, 77):
                custom = (edge,r['A']) if t == -12 else ((second,r['B']) if t == 20 else None)
                s = f.advance(s, skip=target if t == 0 else -1, custom=custom)[0]
                if t >= 0:
                    trace.append(s)
        p, c = f.follow(trace[-1])
        pre = trace[:-1]+p
        code = f.kind(c)[0]
        dry, wet, perm, _ = f.summarize(i,pre,c)
        i0 = len(trace)-1
        s = trace[-1]
        for t in range(i0+1, i0+30):
            s = f.advance(s)[0]
            trace.append(s)
        diff = next((t for t,s in enumerate(trace) if s[1] != ref[t][1]), -1)
        if diff == -1:
            assert norm(trace[-1]) == norm(ref[len(trace)-1])
        assert tuple(r.values())[-5:] == (diff,code,dry,wet,perm)
        if 'A' in r:
            assert (diff == -1) == bool(r['expected'])
        else:
            assert (diff == -1 and code == 'R' and perm == 32) == (9 <= r['cut'] <= 19)


def main():
    tests, issues = indexed('switch.csv'),indexed('proof.csv')
    traces, gaps, curves = indexed('trace.csv'), indexed('gap.csv'), indexed('curve.csv')
    chosen = {(m['life'],m['ring']):m for m in rows('marks.csv') if m['dormant']}
    assert len(chosen)==2 and len(tests)==82
    for r in rows('scan.csv'):
        key = r['life'],r['ring']
        if key not in tests:
            continue
        f = Field(r)
        fixed(f, tests.pop(key), issues.pop(key,[]))
        if key in chosen:
            m = chosen.pop(key)
            timeline(f, m, traces.pop(key))
            intervals(f, m, gaps.pop(key), curves.pop(key))
    assert not any((chosen, traces, gaps, curves, tests, issues))
    print('Absolute dates verified for 3444 gate settings, 970 frames, 122 cuts and 6498 duration pairs.')


if __name__ == '__main__':
    main()
