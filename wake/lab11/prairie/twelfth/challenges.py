"""Intervene on actual branches after fixing the shape. No labels enter a tap."""
from collections import Counter
from itertools import combinations
from functools import cache
from baseline import save
from panel import (Panel, Runner, FULL, ORDER, PERMS, ZERO, split, layouts, waves,
                   movement, digits, outcomes)

RIG = Panel(exposed=7)
REST = split(ZERO,ZERO+ZERO)
ABSENT = (0,)*4
assert all(movement((1,7),(3,5),7)[s] == s for s in (1,2))


def route(xs,ys,late=-1):
    """Compose eight actual pairs of impacts for a single slider."""
    open_start, closed_start = 1,2
    for k in range(8):
        u = 3*((xs>>k)&1)
        v = 3*((ys>>k)&1) + (2.5 if k==late else 0)
        assert max(u+7,v+5) < 11
        shift = movement((1+u,7+u),(3+v,5+v),7)
        open_start,closed_start = shift[open_start],shift[closed_start]
    assert open_start in (1,2) and closed_start in (1,2)
    return (open_start==1,closed_start==1)


route = cache(route)


def mechanism(xset,yset,fault=(-1,-1)):
    """Two full-panel response masks. Each cell still acts independently."""
    j0,k0 = fault
    stay, wake = [],[]
    for x in xset:
        a = b = 0
        for j,y in enumerate(yset):
            up,down = route(x,y,k0 if j==j0 else -1)
            a += int(up)<<j
            b += int(down)<<j
        stay.append(a)
        wake.append(b)
    return tuple(stay),tuple(wake)


def apply(wiring, program):
    stay,wake = program
    return tuple((row & a) | (~row & b) for row,a,b in zip(wiring,stay,wake,strict=True))


def exchange(seq,i,j):
    s = list(seq)
    s[i],s[j] = s[j],s[i]
    return tuple(s)


def readout(wiring,truth):
    # Independently block any subset of the eight working branches.
    exact = 0
    for allow in range(256):
        output = tuple(sum(1 for j in range(8) if (row & allow) & (1<<j)) for row in wiring)
        expected = tuple((own & allow).bit_count() for own in truth)
        exact += int(output == expected)
    return exact


readout = cache(readout)


def selected(a,b):
    frames,(m,n) = waves(a,b)
    assert all(p==REST for p in frames[:14])
    state = RIG.initial
    for k,packet in enumerate(frames):
        state = RIG.tick(state,packet)
        if k==17:
            middle = RIG.open_lines(state)
    final = RIG.open_lines(state)
    # A second physical release can occur at the next double notch.
    m2,n2 = Runner(ORDER+a),Runner(ORDER+b)
    m2.small,m2.large = m.small,m.large
    n2.small,n2.large = n.small,n.large
    quiet = 0
    while not (m2.small == m2.large == 0):
        d,e = m2.move(),n2.move()
        assert d == e == ZERO
        state = RIG.tick(state,split(d,d+e))
        assert RIG.open_lines(state) == final
        quiet += 1
    assert quiet == 7
    for p in frames[14:]:
        d,e = m2.move(),n2.move()
        assert p == split(d,d+e)
    assert RIG.trace_back(state,REST) == final
    x = tuple(sum(1<<k for k,p in enumerate(frames[14:]) if p.x[i][0]==4) for i in ORDER)
    y = tuple(sum(1<<k for k,p in enumerate(frames[14:]) if p.y[j][0]==6) for j in range(8))
    return frames[14:],x,y,middle,final


def compare(live,clamped,extra=(-1,-1),play=-1):
    # Counterfactual arrival comparison, including altered geometry.
    col,k = extra
    truth = []
    for other in clamped:
        changed = 0
        for t,(p,q) in enumerate(zip(live,other,strict=True)):
            for j,(on,off) in enumerate(zip(p.y,q.y,strict=True)):
                if j==play:
                    off = on
                if (j,t)==(col,k):
                    on = tuple(v+2.5 for v in on)
                    off = tuple(v+2.5 for v in off)
                if on != off:
                    changed |= 1<<j
        truth.append(changed)
    return tuple(truth)


def score(wires,truth):
    return sum((a^b).bit_count() for a,b in zip(wires,truth,strict=True))


def tf(pass1,pass2):
    return ("T" if pass1 else "F")+("T" if pass2 else "F")


def test(a,b,all_programs):
    frames,x,y,middle,final = selected(a,b)
    program = mechanism(x,y)
    assert final == apply(FULL,program)
    clamped = [waves(a,b,avoid=i)[0][14:] for i in ORDER]
    truth = compare(frames,clamped)
    assert all(t.bit_count()==1 for t in truth)
    real = sum(truth)
    assert real.bit_count()==4
    passed = tuple(readout(s,truth) for s in (FULL,middle,final))
    remap,replay,shift,retry,rewire = (Counter() for _ in range(5))
    for perm in PERMS:
        if perm == ORDER:
            continue
        crossed = apply(FULL,mechanism(tuple(x[i] for i in perm),y))
        lost,other,outside,rows = outcomes(crossed,truth)
        remap["boards"] += 1
        remap["exact"] += int(crossed==truth)
        remap["missed"] += lost
        remap["foreign"] += other
        remap["outside"] += outside
        remap["rows"] += rows
    for j in range(8):
        root = "live" if real & (1<<j) else "outer"
        if root == "live":
            # Substitute a recorded source in the live and clamped worlds.
            copied = tuple((f.y[j],f.load[j]) for f in frames)
            for trial in (frames,*clamped):
                rendered = [(f.y[:j]+(pulse,)+f.y[j+1:],f.load[:j]+(tail,)+f.load[j+1:])
                            for f,(pulse,tail) in zip(trial,copied,strict=True)]
                if trial is frames:
                    assert rendered == [(f.y,f.load) for f in frames]
                assert all(t[j]==frames[k].y[j] for k,(t,_) in enumerate(rendered))
            blind = compare(frames,clamped,play=j)
            assert sum(t.bit_count() for t in blind)==3
            replay["same"] += 1
            replay["retained"] += int(any(row & (1<<j) for row in final))
            replay["exact"] += int(final==blind)
        for k in range(8):
            test_wire = apply(FULL,mechanism(x,y,(j,k)))
            new_truth = compare(frames,clamped,(j,k))
            assert new_truth == truth
            shift[root+"_"+tf(final==truth,test_wire==truth)] += 1
            shift[root+"_same"] += int(final==test_wire)
            missing = outcomes(test_wire,truth)[0]
            shift[root+"_lost"] += missing
            tried = apply(test_wire,program)
            if missing:
                shift[root+"_repaired"] += int(outcomes(tried,truth)[0]<missing)
    count = outcomes(final,truth)[2]
    for later in all_programs:
        after = apply(final,later)
        missed,different,left,rows = outcomes(after,truth)
        assert not missed and not different
        retry[str(count)+"/"+str(left)] += 1
    repeated = apply(final,program)
    assert repeated == final
    for j,k in combinations(range(8),2):
        columns = exchange(y,j,k)
        new_truth = tuple(sum(bit<<c for c,bit in enumerate(exchange(
            tuple((m>>z)&1 for z in range(8)),j,k))) for m in truth)
        changed = mechanism(x,columns)
        newcomer = apply(FULL,changed)
        experienced = apply(final,changed)
        delta = score(experienced,new_truth)-score(newcomer,new_truth)
        touched = int(bool(real & (1<<j)))+int(bool(real & (1<<k)))
        label = str(touched)+"_"+tf(newcomer==new_truth,experienced==new_truth)
        rewire[label] += 1
        label = str(touched)+"_"+("worse" if delta>0 else "better" if delta<0 else "tie")
        rewire[label] += 1
        rewire[str(touched)+"_lost"] += outcomes(experienced,new_truth)[0]
    return dict(roads=digits(a)+"-"+digits(b),loads=list(passed),remap=remap,
                replay=replay,delay=shift,repeat=retry,swaps=rewire,
                same_again=int(repeated==final))


def main():
    alternatives = []
    for a,b in layouts():
        _,x,y,_,_ = selected(a,b)
        alternatives.append(mechanism(x,y))
    totals = {k:Counter() for k in ("remap","replay","delay","repeat","swaps")}
    totals["loads"] = [0,0,0]
    totals["same_again"] = 0
    totals["boards"] = 0
    for a,b in layouts():
        row = test(a,b,alternatives)
        save(row)
        for name,value in totals.items():
            if name == "loads":
                for i,n in enumerate(row[name]):
                    value[i] += n
            elif name == "same_again":
                totals[name] += row[name]
            elif name == "boards":
                totals[name] += 1
            else:
                value.update(row[name])
    save(totals)


if __name__ == "__main__":
    main()
