"""Independent reconstruction from earlier contact locations and occupied ticks."""

import csv
from functools import lru_cache
from io import StringIO
from typing import NamedTuple


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reader(data, name):
    return csv.DictReader(StringIO(data[name+".csv"].decode("ascii")))


def packed(rows):
    out = StringIO()
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("ascii")


def check(row, expected, where):
    require(row.keys() == expected.keys(), ("columns", where, row.keys() ^ expected.keys()))
    for k, v in expected.items():
        require(str(v) == row[k], (where, row.get("key"), k, v, row[k]))


class Setting(NamedTuple):
    key: str
    n: int
    height: int
    loss: int
    slope: int
    width: int
    shift: int
    x: int
    y: int
    insert: str
    phase: int
    last: int


def census(label):
    require(label in ("dev", "hold"), "unknown grid")
    held = label == "hold"
    phases = (1, 3, 4, 5, 6, 8) if held else (1, 4, 5, 8)
    for i in range(13824 if held else 2304):
        a, clip = divmod(i, 2)
        a, d = divmod(a, len(phases))
        a, insertion = divmod(a, 4)
        a, pins = divmod(a, 3)
        a, position = divmod(a, 3)
        a, span = divmod(a, 2)
        a, gradient = divmod(a, 2 if held else 1)
        a, drop = divmod(a, 2)
        ring, amplitude = divmod(a, 2)
        x, y = (((4, 4), (3, 5), (5, 3)) if held else ((3, 3), (3, 4), (4, 3)))[pins]
        inserted = ("none", "far", "one", "both")[insertion]
        letter = "H" if held else "D"
        sid = letter + str(i).zfill(5)
        opposite = letter + str(i+2*(phases.index(5)-d)).zfill(5)
        yield (Setting(sid, 48+16*ring if held else 32, 6+3*amplitude if held else 5+2*amplitude,
                       1+drop*(2 if held else 1), gradient+1, 1+span*(2 if held else 1),
                       (0, 2, 3)[position] if held else position, x, y, inserted, phases[d], clip),
               opposite)


def geometry(c):
    """Create a flat list first, then mirror the second segment."""
    label = "pit" if c.insert != "none" else ""
    codes = ["plain", "plain", "ridge", label, "plain", "plain"]
    end = [s for s in codes if s]
    seq = end+end[1:len(end)-1+c.last]
    cut = len(end)
    positions = []
    for i, symbol in enumerate(seq):
        a, b = c.shift-c.width, c.shift+c.width
        if symbol == "pit":
            if c.insert == "far":
                a = c.n//4
            if c.insert in ("far", "one"):
                b = c.n//4+1
        if i >= cut:
            a, b = c.n//2-a, c.n//2-b
        positions.append((a % c.n, b % c.n, symbol == "ridge"))
    return cut, tuple(positions)


@lru_cache(maxsize=None)
def queue(entry, phase):
    """Use one occupied tick at a time, never the simulator's finish-time update."""
    released = (entry, phase, 10)
    work = [6, 2, 2]
    total = [entry, 0, 0]  # a has been at work since tick zero.
    for t in range(24):
        waiting = [(a, j) for j, a in enumerate(released) if a <= t and work[j] > 0]
        if not waiting:
            continue
        for _, j in waiting:
            total[j] += 1
        work[min(waiting)[1]] -= 1
    require(not any(work), "overlap between rounds")
    return tuple(total)


class Reading(NamedTuple):
    left: int
    right: int
    u: int
    v: int
    stuck: bool
    old: tuple
    new: tuple
    change: str


def independent(c, positions, arm):
    """A pin sees the largest still surviving ridge since its most recent wipe."""
    first, second = (i for i, (_, _, full) in enumerate(positions) if full)
    replay = [(second, c.n//2, c.height)]
    if arm == "blank":
        replay = []
    elif arm != "erase":
        location = c.n//2 if arm == "opposite" else 0
        height = (12 if c.n == 32 else 15)-c.height if arm == "swap" else c.height
        replay.append((first-int(arm == "early"), location, height))

    def depth(i, pin):
        survived = [0]
        for j, center, height in replay:
            if j >= i or any(pin in positions[t][:2] for t in range(j+1, i)):
                continue
            span = min((center-pin) % c.n, (pin-center) % c.n)
            survived.append(height-span*c.slope-(i-j)*c.loss)
        return max(survived)

    output = []
    for i, (left, right, ridge) in enumerate(positions):
        require(left != right, "overlapping pins")
        a, b = depth(i, left), depth(i, right)
        u, v = max(c.x-a, 0), max(c.y-b, 0)
        jam = c.x > a+1 or c.y > b+1
        extra = int(arm != "blank" and ridge)*2
        old = queue(6+extra, c.phase)
        new = queue((10 if jam else 4)+extra, c.phase)
        changes = [q-p for p, q in zip(old, new)]
        label = "h" if max(changes) > 0 else "g" if min(changes) < 0 else "f"
        output.append(Reading(a, b, u, v, jam, old, new, label))
    return tuple(output)


class History(NamedTuple):
    direct: tuple
    times: tuple
    promise: str
    jam: tuple
    contact: tuple


def rule_value(u, v, version):
    if version == "spring":
        # Integration in unit steps gives 1+3+5+... up to each full displacement.
        used = sum(2*k+1 for length in (u, v) for k in range(length))
        return used <= 2
    return u+v < (3 if version == "bar" else 2)


def code(values):
    return "x"+"".join(str(t) if t < 10 else chr(ord("A")+t-10) for t in values)


def verify_path(c, arm, version, contact, record, baseline):
    actions, times, jams = [], [], []
    for i, reading in enumerate(contact):
        if arm in ("gear", "blank", "fast"):
            direct = arm == "fast"
        elif arm == "fresh":
            direct = rule_value(c.x, c.y, version)
        elif arm == "stick" and any(actions):
            direct = True
        else:
            direct = rule_value(reading.u, reading.v, version)
        actions.append(int(direct))
        times.append(reading.new if direct else reading.old)
        jams.append(int(direct and reading.stuck))
    promise = "".join(r.change for r in contact)
    out = dict(key=c.key, left=code(r.left for r in contact), right=code(r.right for r in contact),
               direct=code(actions), stalled=code(jams), if_direct=promise)
    for j, name in enumerate("abc"):
        out[name] = code(t[j] for t in times)
        changes = [t[j]-old.old[j] for t, old in zip(times, baseline)]
        out["delta_"+name] = "".join("." if g == 0 else "f" if g < 0 else "s" for g in changes)
    check(record, out, (arm, version))
    return History(tuple(actions), tuple(times), promise, tuple(jams), contact)
