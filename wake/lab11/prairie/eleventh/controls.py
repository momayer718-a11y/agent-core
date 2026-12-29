"""Counterfactuals on every only-C improvement, ordered by registration."""
from board import Board, designs, LIVE, LOST, KEPT, E
from vents import layouts, outlets, orbit
from join import Joined, joined, rating, series, LOOP

FIELDS = """group h w r extra x hole time length gap connected g run both
c_time c_length c_touches shared changed erase copy copy_u erased
copied strong pipes broken wrong interrupt""".split()


def settings():
    for h, w, r in designs():
        yield 1, h, w, r, -1
    for shape in layouts():
        yield 2, *shape
    for shape in joined():
        yield 3, *shape


def make(config, east=None):
    group, h, w, r, extra = config
    if group == 3:
        return Joined(h, w, r, extra, east)
    if group == 1:
        return Board(h, w, r, east=east)
    return Board(h, w, r, outlets(h, extra), east)


def pipes(log):
    edges = set()
    for a, b in zip(log, log[1:]):
        if a.outlet ^ 2 == b.inlet and a.cell != b.cell:
            edges.add(tuple(sorted((a.cell, b.cell))))
    return edges


def blocked(config, x, a, b):
    trial = make(config)
    for s, t in ((a,b), (b,a)):
        choices = [p for p,(d,q,_,_) in enumerate(trial.wire[s])
                   if d == t and q == p ^ 2]
        p, = choices
        trial.wire[s][p] = (s, p, -1, LIVE)
    return trial.flight(x)


def fingerprint(log):
    return [(e.cell,e.inlet,e.outlet,e.state) for e in log]


def history(config, x, board, table):
    group, h, w, r, extra = config
    u = table[x]
    c, g = table[u.end], table[u.cut]
    run = series(table, u)
    assert u.touches == 1 and u.exit >= 0 and run != 0
    assert rating(u,g) != "fast"
    both = 0
    if run == -1:
        path, index = orbit(table,x)
        assert index > 0
        both = int(all(table[z].touches == 1 and table[z].length <= u.length
                       for z in path[1:]))
    a, b = [], []
    assert board.flight(x,log=a) == u
    assert board.flight(u.end,log=b) == c
    out, back, new = a[:u.time], a[u.time:], b[:c.time]
    for cap, hits in ((LOST,0), (KEPT,1)):
        log = []
        cut = make(config, cap).flight(x, log=log)
        assert cut.exit == cap and cut.end == u.cut and cut.touches == hits
        assert fingerprint(log) == fingerprint(out)
    # External replay from the disconnected copy at the same incident port.
    log = []
    replay = board.flight(u.cut, start=(u.hole*w+w-1,E), log=log)
    assert log == back and replay.end == u.end and replay.exit == u.exit
    wrong = []
    for k in range(h):
        if k == u.hole:
            continue
        wiring = list(range(h))
        wiring[k], wiring[u.hole] = u.hole, k
        log = []
        t = make(config, wiring).flight(x, log=log)
        assert log[:u.time] == out and t.cut == u.cut
        assert log[u.time].cell == k*w+w-1 and log[u.time].inlet == E
        if t.exit == LOOP:
            wrong.append("loop")
        elif t.touches != 1:
            wrong.append("multi")
        else:
            delta = t.length - u.length
            wrong.append(str(delta) + "/" + rating(u,table[t.end]))
    overlap = set(e.cell for e in out)
    overlap.intersection_update(e.cell for e in back)
    overlap.intersection_update(e.cell for e in new)
    shared = sum(board.bits[i] for i in overlap)
    changed = shared & (u.end ^ u.cut)

    def effect(z):
        return rating(u, table[z])

    def import_mask(z, mask):
        return effect((z & ~mask) | (u.end & mask))

    erase = effect(u.end ^ changed)
    copy, copy_u = import_mask(u.cut,changed), import_mask(x,changed)
    erased = copied = strong = 0
    for flag in board.bits:
        if not (flag & changed):
            continue
        if effect(u.end ^ flag) != "fast":
            erased |= flag
        if import_mask(u.cut,flag) == "fast":
            copied |= flag
        if (flag & erased & copied & (x ^ u.end)) and import_mask(x,flag) == "fast":
            strong |= flag
    edges = pipes(out) & pipes(back) & pipes(new)
    lost = [str(i) + "." + str(j) for i, j in sorted(edges)
            if rating(u,blocked(config, u.end, i, j)) != "fast"]
    interrupt = "-"
    if run < 0 or run >= 2:
        assert effect(c.end) == "fast"
        shot = make(config, KEPT).flight(u.end)
        assert shot.end == c.cut and shot.length == c.time
        interrupt = effect(shot.end)
    return (*config, x, u.hole, u.time, u.length, u.cut, u.end, rating(u,g),
            run, both, c.time, c.length, c.touches, shared, changed,
            erase, copy, copy_u, erased, copied, strong, len(edges),
            ",".join(lost) or "-", ",".join(wrong), interrupt)


def cases():
    for config in settings():
        p = make(config)
        table = p.table()
        for x, u in enumerate(table):
            if u.exit >= 0 and u.touches == 1:
                if rating(u,table[u.end]) == "fast" and rating(u,table[u.cut]) != "fast":
                    yield history(config,x,p,table)


def main():
    print(*FIELDS, sep="\t")
    for values in cases():
        assert len(values) == len(FIELDS)
        print(*values, sep="\t", flush=True)


if __name__ == "__main__":
    main()
