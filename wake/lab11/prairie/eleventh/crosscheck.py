"""Reconstruct the published filters and interventions from inverse segments."""
from inverse import NORTH, EAST, NO_EXIT, Rim

DIR = "NESW"


def label(ref, leg, exact=True):
    if leg.drain == NO_EXIT:
        return "loop"
    if leg.hits == 0:
        return "miss"
    if exact and leg.row != ref.row:
        return "other"
    return ("fast" if leg.arrival < ref.arrival else
            "slow" if leg.arrival > ref.arrival else "tie")


def following(trips, u, start):
    # The returned path includes only earlier, same-port, completed trips.
    history = {}
    while start not in history:
        t = trips[start]
        if label(u,t) != "fast":
            return list(history), False
        history[start] = True
        start = t.final
    return list(history), True


def segment_sets(events, inner):
    cells = [e.pin//4 for e in events]
    nodes = set(cells)
    rails = set()
    for i,e in enumerate(events[:-1]):
        if inner.cable[e.pout] >= 0:
            rails.add(tuple(sorted((cells[i],cells[i+1]))))
    return nodes,rails


def confirm_record(config, board, trips, data, renewal):
    group, h, w, r, arg, x = config
    m = board.inner
    u = trips[x]
    c = trips[u.final]
    seq, forever = following(trips,u,u.final)
    both = forever and all(trips[v].hits == 1 and trips[v].steps <= u.steps for v in seq)
    direct, quick = [], []
    assert board.run(x,record=direct) == u
    assert board.run(u.final,record=quick) == c
    assert board.stepwise(x) == (direct,"exit")
    assert board.stepwise(u.final) == (quick,"exit")
    assert direct[u.arrival-1].after == u.midway
    out, back = direct[:u.arrival], direct[u.arrival:]
    independent = []
    sham = board.run(u.midway,record=independent,start=board.east(u.row))
    assert independent == back and sham.final == u.final
    parts = [segment_sets(a,m) for a in (out,back,quick[:c.arrival])]
    nodes, rails = [set.intersection(*col) for col in zip(*parts)]
    common = sum(m.mirror[4*i] for i in nodes)
    delta = 0
    for e in back:
        if e.pin//4 in nodes:
            delta ^= m.mirror[e.pin]
    assert delta == common & (u.midway ^ u.final)

    def effect(i):
        return label(u,trips[i])

    def graft(source, mask):
        return effect(source ^ ((source ^ u.final) & mask))

    erased, copied, both_way = 0,0,0
    for i in nodes:
        bit = m.mirror[i*4]
        if delta & bit:
            if effect(u.final ^ bit) != "fast":
                erased += bit
            if effect(u.midway ^ bit) == "fast":
                copied += bit
            if erased & copied & bit and graft(x,bit) == "fast":
                both_way += bit
    blocked = []
    for i,j in sorted(rails):
        changed = Rim(m, group, r, arg, sealed=(i,j))
        if not changed.blocked_result(u.final,u):
            blocked.append(str(i)+"."+str(j))
    alternates = []
    for k in range(h):
        if k == u.row:
            continue
        changed = Rim(m,group,r,arg,swap=(u.row,k))
        cut = []
        s = changed.run(x,record=cut)
        assert cut[:u.arrival] == out
        if s.drain == NO_EXIT:
            alternates.append("loop")
        elif s.hits > 1:
            alternates.append("multi")
        else:
            alternates.append(str(len(cut)-len(direct))+"/"+effect(s.final))
    expected = [*config,u.row,u.arrival,u.steps,u.midway,u.final,
                effect(u.midway),-1 if forever else len(seq),int(both),
                c.arrival,c.steps,c.hits,common,delta,effect(u.final ^ delta),
                effect(u.midway ^ delta),graft(x,delta),erased,copied,both_way,
                len(rails),",".join(blocked) or "-",",".join(alternates),
                effect(quick[c.arrival-1].after) if forever or len(seq)>=2 else "-"]
    assert list(map(str,expected)) == data, (config,data,expected)
    if both:
        confirm_fourth(board, trips, seq, x, out, back, renewal.pop(config))


def movement(events, first, width, f):
    def cost(seq):
        cols = [e.pout//4 for e in seq if e.pout%4 == NORTH and e.pout//4 < width]
        return [len(seq),sum(abs(c-f) for c in cols),len(cols)]
    return [cost(events[:first]),cost(events)]


def confirm_fourth(board, trips, seq, x, out, back, data):
    b = board.inner
    u = trips[x]
    y = u.final
    c = trips[y]
    assert data["strict"] == int(label(u,trips[u.midway]) in ("tie","slow"))
    assert data["renew"] == int(u.midway == x == c.midway and c.final == y)
    f = data["case"][4]
    series = []
    merge = []
    for z in seq:
        trace, status = board.stepwise(z)
        assert status == "exit"
        if z == y:
            j = 0
            # Find the common pre-contact suffix by matching backwards.
            while j < min(u.arrival,c.arrival) and out[-j-1] == trace[c.arrival-j-1]:
                j += 1
            if j:
                q = out[-j]
                merge = [u.arrival-j,c.arrival-j,q.pin//4,DIR[q.pin%4],q.before]
        series.append(movement(trace,trips[z].arrival,b.w,f))
    base = movement(out+back,u.arrival,b.w,f)
    assert series == data["others"] and base == data["base"] and merge == data["merge"]
    for k in (0,1,4):
        def clock(trip):
            return [a+d+k*m for a,d,m in trip]
        high = list(map(max,zip(*map(clock,series))))
        assert data["score"][str(k)] == clock(base)+high

    def probe(idx):
        a = trips[idx]
        path, permanent = following(trips,u,idx)
        tag = "brief" if path else "no"
        if permanent:
            tag = "clean"
            for v in path:
                if trips[v].hits != 1 or trips[v].steps > u.steps:
                    tag = "always"
        return [idx,a.arrival,a.row,a.hits,a.steps,a.drain,tag]

    assert [probe(j.before) for j in back]+[probe(y)] == data["prefix"]
    last = back[-1]
    assert data["last"] == last.pin//4
    substitutes = {str(i):probe(last.before ^ b.mirror[4*i]) for i in range(b.n)
                   if i != last.pin//4}
    assert substitutes == data["offset"]
    ports = {}
    for p in b.rim:
        if p == back[0].pin:
            continue
        # Unfold boundary-to-boundary paths, extracting at the requested hit.
        pos, state, needed = p,u.midway,len(back)
        while True:
            word = b.faces[pos][state]
            end = word & 63
            state = (word >> 6) % b.size
            time = word >> (b.n+6)
            if time > needed:
                tail = []
                b.unravel(end,state,tail)
                state = tail[needed-1].after
                needed = 0
                fate = "held"
                break
            needed -= time
            pos = board.routes[end]
            if end%4 == EAST:
                fate = "touch"
                break
            if pos == -1:
                fate = "short" if needed else "exit"
                break
            if not needed:
                fate = "held"
                break
        same = int(p//4 == back[0].pin//4)
        ports[str(p//4)+DIR[p%4]] = [len(back)-needed,fate,same,
                                     probe(state) if fate in ("held","exit") else []]
    assert ports == data["ports"]
