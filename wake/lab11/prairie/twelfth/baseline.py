"""First test, including all controls and symmetry generators."""
from collections import Counter
import json
from panel import (Panel, waves, reference, digits, layouts, outcomes, split,
                   ZERO, FULL, MODES, WIRES, ORDER, link_string)


def save(row):
    print(json.dumps(row,sort_keys=True,separators=(",",":")),flush=True)


def path(rig,frames):
    state = rig.initial
    for packet in frames:
        state = rig.tick(state,packet)
        yield state


def episode(rig,a,b,mode):
    frames,(m,n) = waves(a,b,mode)
    assert len(frames) == 22
    trace = list(path(rig,frames))
    assert all(v == rig.initial for v in trace[:14])
    lines = [rig.open_lines(v) for v in trace[13:]]
    state = trace[-1]
    seen, later = {}, []
    while (state,m.state(),n.state()) not in seen:
        seen[state,m.state(),n.state()] = len(later)
        u,v = m.move(),n.move()
        assert u == v == ZERO
        packet = split(u,u+v)
        state = rig.tick(state,packet)
        actual = rig.open_lines(state)
        if not later:
            assert rig.trace_back(state,packet) == actual
        later.append(actual)
    return lines+[later[0]],later,seen[state,m.state(),n.state()],trace


def swap(a,i):
    r = list(a)
    r[i],r[i+1] = r[i+1],r[i]
    return tuple(r)


def symmetry(rig,a,b,trace,truth):
    # Generate the three permutation groups by adjacent exchanges.
    tested = 0
    for which in ("row","outsider","socket"):
        for i in range(7 if which=="socket" else 3):
            p = swap(ORDER,i) if which=="row" else ORDER
            q = swap(ORDER,i) if which=="outsider" else ORDER
            wires = tuple(p[u] if u<4 else 4+q[u-4] for u in WIRES)
            if which == "socket":
                wires = swap(wires,i)
            aa,bb = tuple(p[t] for t in a),tuple(q[t] for t in b)
            alt,_ = waves(aa,bb,first=p,other=q,wires=wires)
            for v,z in zip(trace,path(rig,alt),strict=True):
                want = tuple(swap(row,i) for row in v) if which=="socket" else v
                assert tuple(z[t] for t in p) == want
            changed = reference(aa,bb,first=p,other=q,wires=wires)
            for k,row in enumerate(truth):
                want = row
                if which == "socket":
                    cid = row.bit_length()-1
                    want = 1<<swap(tuple(range(8)),i)[cid]
                assert changed[p[k]] == want
            tested += 1
    return tested


def main():
    rig = Panel()
    assert rig.open_lines(rig.initial) == FULL
    for mode in MODES:
        patterns = [Counter() for _ in range(10)]
        earliest,periods,stable = Counter(),Counter(),Counter()
        observed = Counter()
        examples = {}
        checks = 0
        for a,b in layouts():
            name = digits(a)+"-"+digits(b)
            lines,later,index,trace = episode(rig,a,b,mode)
            truth = reference(a,b)
            assert len(set(truth)) == 4 and all(j.bit_count()==1 for j in truth)
            affected = reference(a,b,mode=mode)
            observed[sum(t.bit_count() for t in affected)] += 1
            if mode=="both":
                checks += symmetry(rig,a,b,trace,truth)
            times = []
            for k,row in enumerate(lines):
                code = ",".join(map(str,outcomes(row,truth)))
                patterns[k][code] += 1
                examples.setdefault(code,[name,k,link_string(row)])
                if row == truth:
                    times.append(k)
            earliest[min(times,default=-1)] += 1
            periods[str(index)+"/"+str(len(later)-index)] += 1
            if all(v == truth for v in later):
                stable["exact"] += 1
            if all(v == later[0] for v in later):
                stable["constant"] += 1
            if lines[-1] == FULL:
                stable["full_next"] += 1
        save(dict(mode=mode,steps=patterns,first=earliest,periods=periods,
                  after=stable,observed=observed,symmetry=checks,example=examples))


if __name__ == "__main__":
    main()
