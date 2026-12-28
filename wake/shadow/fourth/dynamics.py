"""Four-slot synthetic handoffs. Only the outgoing tray and its read set reach erase()."""
from dataclasses import dataclass, replace
from itertools import product

BATCHES = ("RPUD", "SGF", "LHN", "XCJ")
PANELS = ("base", "off", "donor", "hidden", "blank", "naked", "count", "skeleton",
          "shuffled", "sham", "cargo", "foreign", "reopen", "block",
          "splice1", "splice2", "splice3")
PAD = (None,) * 4


def parameters():
    return product(range(4), repeat=4)


def layout(a, b):
    return (a, b, (a+b) % 4, (a+2*b) % 4)


def card(code, value, age, pointer):
    # A code changes with each generation. P needs the last hole to select a card.
    if code == "P":
        return tuple((value + age + j - pointer) % 4 for j in range(4))
    return ((value + age) % 4, None, None, None)


def decode(code, cargo, age, holes):
    if cargo == PAD:
        return None
    index = 0
    if code == "P" and age:
        if not holes:
            return None
        index = holes[-1][0]
    return (cargo[index] - age) % 4


def place(tray, pos, payload):
    assert tray[pos] is None and payload is not None
    tray[pos] = payload


def initialize(code, r, a, b):
    trays = [[None]*4 for _ in range(4)]
    route = layout(a, b)
    if code in "RPUDSGF":
        for t in (range(4) if code in "SG" else [0]):
            place(trays[t], r if code in "UD" else route[t], card(code, r, t, 0))
    else:
        # These programs use inert markers. No answers are written on them.
        for t in range(3):
            positions = [route[t]]
            if code == "X":
                positions = [r]
            if code == "C":
                positions = [(route[t]+j) % 4 for j in range(r+1)]
            if code == "J":
                positions = [a, b, (r-a-b) % 4][t:t+1]
            for pos in positions:
                place(trays[t], pos, PAD)
    return trays, [True] + [code != "G"]*3, ("|" * (r+1) if code == "H" else "")


def read(tray, opened):
    if not opened:
        return [], PAD
    used, content = [], []
    for pos, value in enumerate(tray):
        if value is not None:
            used.append(pos)
            if value != PAD:
                content.append(value)
    assert len(used) <= 4 and len(content) <= 1
    return used, content[0] if content else PAD


def erase(tray, used):
    before = tray[:]
    assert len(set(used)) == len(used) and used
    for address in used:
        assert tray[address] is not None
        tray[address] = None
    diff = tuple(j for j in range(4) if before[j] != tray[j])
    assert diff == tuple(used) and tray == [None]*4
    return diff


@dataclass(frozen=True)
class View:
    cargo: tuple = PAD
    holes: tuple = ()
    remaining: tuple = ()
    shape: str = ""


def footprint(holes):
    return View(holes=holes, remaining=tuple(4-len(m) for m in holes))


def handoff(code, initial, route, splice_at=0, substitute=None):
    """A queue of trays, with previous reads explicitly re-used for the next cut."""
    trays, opened, shape = initial
    views, log, holes = [], [], ()
    used, active = read(trays[0], opened[0])
    for t in (1, 2, 3):
        value = decode(code, active, t-1, holes)
        if t == splice_at:
            value = substitute  # At the reader boundary, never the test answer.
        written, toggled = [], 0
        if code in "RPUD":
            slot = value if code in "UD" else route[t]
            place(trays[t], slot, card(code, value, t, used[0]))
            written.append(t)
        elif code == "G":
            opened[t] = True
            toggled = 1
        elif code == "F" and t == 1:
            for j in range(1, 4):
                place(trays[j], route[j], card(code, value, j, 0))
                written.append(j)
        removed = erase(trays[t-1], used)
        holes += (removed,)
        log.append(dict(used=used, removed=list(removed), readout=value,
                        written=written, toggled=toggled))
        used, active = read(trays[t], opened[t])
        views.append(replace(footprint(holes), cargo=active, shape=shape))
    return views, log


def blocked(initial, natural):
    # Clamp damage to the original run. No writer or opener is called here.
    trays, opened, shape = initial
    return [replace(v, cargo=read(trays[t], opened[t])[1], shape=shape)
            for t, v in enumerate(natural, 1)]


def predict(code, t, view, guess, probe):
    """Only current observations and the fixed fallback, not the source history."""
    decoded = decode(code, view.cargo, t, view.holes)
    if decoded is not None:
        return decoded
    if code in "DX" and view.holes:
        return view.holes[-1][0]
    if code == "C" and view.remaining:
        return 3 - view.remaining[-1]
    if code == "J" and len(view.holes) == 3:
        return sum(row[0] for row in view.holes) % 4
    if code == "H" and view.shape:
        return len(view.shape) - 1
    if code == "L" and probe is not None:
        return probe(0)
    return guess


def observations(code, params):
    """Return host evidence separately from the sole detector input."""
    r, a, b, g = params
    donor = (r+1) % 4
    route = layout(a, b)
    initial = initialize(code, r, a, b)
    stock = sum(cell is not None and cell != PAD for tray in initial[0] for cell in tray)
    main, log = handoff(code, initial, route)
    other, foreign_log = handoff(code, initialize(code, donor, a, b), route)
    panels = {"base": main, "off": main, "donor": other,
              "hidden": [View(cargo=v.cargo) for v in main],
              "blank": [footprint(v.holes) for v in main],
              "naked": [View()]*3, "reopen": [View()]*3,
              "count": [View(remaining=v.remaining) for v in main],
              "skeleton": [View(shape=v.shape) for v in main],
              "cargo": [replace(v, cargo=w.cargo) for v, w in zip(main, other, strict=True)],
              "foreign": [footprint(w.holes) for w in other],
              "block": blocked(initialize(code, r, a, b), main)}
    # Two different controls: preserve the number, or replace both address and number.
    neutral = (b, a, (a+2*b+1) % 4)
    shuffled = tuple(tuple(sorted((z+j) % 4 for j in range(len(mask))))
                     for z, mask in zip(neutral, main[-1].holes, strict=True))
    sham = tuple((z,) for z in neutral)
    panels["shuffled"] = [footprint(shuffled[:t]) for t in (1, 2, 3)]
    panels["sham"] = [footprint(sham[:t]) for t in (1, 2, 3)]
    for t in range(1, 4):
        donor_read = foreign_log[t-1]["readout"]
        panels["splice"+str(t)], _ = handoff(code, initialize(code, r, a, b), route, t, donor_read)
    assert set(panels) == set(PANELS)
    out, calls = {}, {}
    for name in PANELS:
        out[name] = []
        accesses = []
        for t, view in enumerate(panels[name], 1):
            def ask(x):
                assert name in ("base", "reopen") and x == 0 and t not in accesses
                accesses.append(t)
                return (x+r) % 4
            value = predict(code, t, view, g, ask if name in ("base", "reopen") else None)
            out[name].append((t + value) % 4)
        if accesses:
            calls[name] = accesses
    host = dict(stock=stock, actions=log, shuffled=shuffled, sham=sham, probes=calls)
    return out, host
