"""An ordinary setup job and a hidden change of material lifetime."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import product

from bounds import past
from press import Run, visible
from record import (compare, elapsed, faster, first_index, first_receipt,
                    fork, row, table)
from revision import decide
from rule import decide as original


@dataclass(frozen=True)
class Setting:
    key: str
    lag: int
    lead: int
    load: int
    extra: int
    site: int
    q: int
    old: int
    new: int
    period: int = 18
    radius: int = 5
    drift: int = 2
    event: int = 9

    def dates(self, i, away, plain):
        t = i*self.period
        prep = {self.event: self.load, self.event+1: self.extra}.get(i, 0)
        if i == self.site:
            prep += self.q
        return (t+self.radius-(self.lead if i == self.event and not plain else 0),
                t-(self.drift if away and i >= 6 else 0), prep)

    @property
    def change(self):
        if self.new == self.old:
            return "same"
        return "shorter" if self.old > self.new else "longer"


def schedule(lag):
    if lag not in (0, 15):
        raise ValueError("not registered")
    name = "T" if lag == 0 else "U"
    terms = ((0, 0), (1, 1), (1, 0), (2, 1))
    work = ((0, 0), (2, 1), (2, 2), (7, 1), (7, 2))
    for j, (term, extra, setup, old, new) in enumerate(product(
            terms, range(3), work, range(4), range(4))):
        yield Setting(f"{name}{j:04d}", lag, *term, extra, *setup, old, new)


MASK = {"hide2": (2,), "hide10": (10,), "both": (2, 10), "hide7": (7,)}
PANELS = {"paths": ("guard", "base", "now", "keep"),
          "pin": ("plain", "quit", "cool1"), "hide": tuple(MASK)}
OBSERVE = ("guard", "base", "cool1", *MASK)


def frame(records, when, arm):
    rows = visible(records, when)
    if arm not in MASK:
        return rows
    return tuple(t[:3]+(None, None) if j in MASK[arm] else t for j, t in enumerate(rows))


def execute(p, away, arm):
    rule = original if arm == "base" else decide
    a, b, hits = [], [], []
    mark = None
    for i in range(p.event+8):
        at, bt, prep = p.dates(i, away, arm == "plain")
        if i and max(a[-1][3], b[-1][3]) > min(at, bt):
            raise ArithmeticError("unfinished")
        if arm == "now":
            u = v = 0
        else:
            v = rule(visible(b, bt))
            if arm in ("keep", "plain", "quit") and i >= p.event+2:
                u = int(arm != "quit")
            else:
                u = rule(frame(a, at, arm))
        sa, sb = at+u+prep, bt+v
        if not (bt < at and sb < sa and (not i or sb-a[-1][2] > p.radius)):
            raise ArithmeticError("wrong order")
        if u not in (0, 1) or v not in (0, 1):
            raise ArithmeticError("wait")
        cost_a = cost_b = 1
        if mark is not None:
            stamp, limit, erased = mark
            cost_a += 2*int(sa-stamp <= limit and not erased)
            cost_b += int(sb-stamp <= limit)
        da, db = sa+cost_a, sb+cost_b
        a.append((at, u, sa, da, da+p.lag))
        b.append((bt, v, sb, db, db+p.lag))
        hit = sa-sb <= p.radius
        hits.append(int(hit))
        lifetime = p.period + (p.old if i < 6 else p.new)
        mark = (sa, lifetime, i == 1 and arm == "cool1") if hit else None
    return Run(tuple(a), tuple(b), tuple(hits))


def summary(p, worlds, arm):
    e = p.event
    t = e+2
    keep, free = worlds
    stay, away = keep[arm], free[arm]
    safe = intact = need = unneeded = habit = True
    passive = stay.a[:e+1] == away.a[:e+1]
    for j, runs in enumerate(worlds):
        for drive in "ab":
            seq = getattr(runs[arm], drive)
            now = getattr(runs["now"], drive)
            hold = getattr(runs["keep"], drive)
            quit_now = getattr(runs["quit"], drive)
            target = int(drive == "a")
            habit &= (all(x[1] == target for x in seq[4:6]) and
                      sum(map(elapsed, seq[4:6])) < sum(map(elapsed, now[4:6])))
            passive &= all(x[1] == target for x in seq[(4 if target else 0):t])
            safe &= faster(seq[t:], hold[t:], bool(j and target))
            if j:
                unneeded &= faster(quit_now[t:], hold[t:], bool(target))
                intact &= all(elapsed(x) <= elapsed(y) for x, y in zip(seq[t:], hold[t:]))
            else:
                need &= faster(hold[t:], quit_now[t:])
    wrong = any(not job[1] for job in stay.a[t:])
    retired = not any(job[1] for job in away.a[t+1:])
    success = all((habit, passive, safe, intact, need, unneeded, not wrong, retired))
    seen = first_index(frame(stay.a[:i], x[0], arm) != frame(away.a[:i], y[0], arm)
                       for i, (x, y) in enumerate(zip(stay.a, away.a)))
    result = dict(pair=p.key, arm=arm, habit=int(habit), passive=int(passive),
                  need=int(need), free=int(unneeded), visible=seen, choice=fork(stay.a, away.a),
                  wrong=int(wrong), retired=int(retired), no_worse=int(safe), intact=int(intact),
                  success=int(success))
    for which, runs in zip(("stay", "away"), worlds):
        seq = runs[arm].a
        stop = first_index(i >= t and not x[1] for i, x in enumerate(seq))
        back = first_index(stop != "" and i > stop and x[1] for i, x in enumerate(seq))
        result.update({which+"_stop": stop, which+"_back": back,
                       which+"_changed": fork(seq, runs["guard"].a),
                       which+"_read": "" if e+1 in MASK.get(arm, ()) else first_receipt(seq, e+1),
                       which+"_old": seq[2][3]-seq[2][2], which+"_new": seq[e+1][3]-seq[e+1][2]})
    return result


def certificates(family):
    """Same setup, lead, preparation and lag. Vary both hidden lifetimes."""
    frames = {p.key: tuple(past(seq) for seq in kept) for p, kept in family}
    for p, (_, away) in family:
        earlier = frames[p.key][1][:p.event+4]
        for tag, test in (("fixed", lambda z: z.old == z.new),
                          ("durable", lambda z: z.old <= z.new), ("any", lambda z: True)):
            if not test(p):
                continue
            match = [spec.key for spec, _ in family if test(spec)
                     and frames[spec.key][0][:p.event+4] == earlier]
            finish = [spec.key for spec, kept in family if test(spec) and kept[0] == away]
            yield dict(pair=p.key, family=tag, same=int(p.key in match),
                       count=len(match), witness=match[0] if match else "",
                       drain=len(finish), last=finish[0] if finish else "")


def account(books, p, worlds):
    contrasts = (("keep", "plain"), ("guard", "keep"), ("guard", "plain"),
                 ("base", "keep"), ("quit", "keep"), ("cool1", "guard"),
                 *((name, "guard") for name in MASK))
    for j, runs in enumerate(worlds):
        for arm, ref in contrasts:
            for tag, start in (("all", 0), ("post", p.event+2)):
                for drive in "ab":
                    k = (p.lag, p.change, j, tag, arm, ref, drive)
                    compare(books[k], getattr(runs[arm], drive)[start:],
                            getattr(runs[ref], drive)[start:])


def timing(books, p, early, late):
    for j in range(2):
        for arm in ("keep", "guard"):
            for drive in "ab":
                k = (p.lag, p.change, j, p.q, arm, drive)
                compare(books[k], getattr(early[j][arm], drive), getattr(late[j][arm], drive))


def study(lag):
    """Material census for one lag. T and U can be processed separately."""
    out = defaultdict(list)
    books, setups = defaultdict(Counter), defaultdict(Counter)
    pending = {}
    family = []
    for p in schedule(lag):
        out["settings"].append(asdict(p))
        worlds = [{arm: execute(p, away, arm) for names in PANELS.values() for arm in names}
                  for away in (0, 1)]
        for panel, names in PANELS.items():
            for arm in names:
                for j, runs in enumerate(worlds):
                    out[panel].append({"arm": arm} | row(p, j, runs[arm], runs["keep"]))
        for arm in OBSERVE:
            out["scores"].append(summary(p, worlds, arm))
        account(books, p, worlds)
        slot = (p.lead, p.load, p.extra, p.q, p.old, p.new)
        if p.site == 2:
            pending[slot] = worlds
        if p.site == 7:
            timing(setups, p, pending.pop(slot), worlds)
        family.append((p, tuple(runs["keep"].a for runs in worlds)))
        if len(family) == 16:
            out["bounds"].extend(certificates(family))
            family = []
    if pending or family or len(out["settings"]) != 960:
        raise ArithmeticError("incomplete sweep")
    for tag, fields, ledger in (
            ("bills", "lag change away window arm ref side", books),
            ("timing", "lag change away q arm side", setups)):
        out[tag] = [dict(zip(fields.split(), key)) | dict(vals) for key, vals in ledger.items()]
    return {"wear"+str(lag)+"_"+name+".csv": table(rows) for name, rows in out.items()}
