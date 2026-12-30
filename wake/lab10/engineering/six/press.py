"""Two separate drives coupled by a short pulse and a delayed recovery cost."""

from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Pair:
    key: str
    period: int
    radius: int
    drift: int
    tail: int
    lead: int
    load: int
    extra: int
    event: int
    lag: int

    def dates(self, i, shifted, plain=False):
        tick = self.radius + i * self.period
        a = tick - (self.lead if i == self.event and not plain else 0)
        b = tick - self.radius - (self.drift if shifted and i >= 6 else 0)
        prepare = {self.event: self.load, self.event+1: self.extra}.get(i, 0)
        return a, b, prepare


def generate(letter, settings):
    for k, params in enumerate(product(*settings)):
        delay = {"zero": 0, "edge": params[0]-3, "long": params[0]+1}[params[-1]]
        yield Pair(f"{letter}{k:04d}", *params[:-1], delay)


def development():
    return generate("D", ((16, 19), (4, 5), (1, 3), (0, 1, 2), (0, 1, 2),
                          (0, 1), (0, 1), (8, 10), ("zero", "edge")))


def visible(old, at, patch=None):
    history = []
    for i, (a, w, s, d, k) in enumerate(old):
        if patch is not None and patch[0] == i:
            d, k = patch[1:]
        announced = k is not None and k <= at
        history.append((at-a, w, s-a if s <= at else None, d-a if announced else None,
                        k-a if announced else None))
    return tuple(history)


@dataclass(frozen=True)
class Run:
    a: tuple
    b: tuple
    hits: tuple


def simulate(pair, shifted, decide, arm="usual", donor=None):
    """Old work is complete before either drive is used in the next cycle."""
    e = pair.event
    patch = None
    if arm == "hide":
        patch = (e+1, None, None)
    if arm == "message":
        patch = (e+1, *donor.a[e+1][3:])
    a, b, hits = [], [], []
    when_a = when_b = last = None
    lifetime = pair.period + pair.tail
    for i in range(e+8):
        at, bt, setup = pair.dates(i, shifted, arm == "plain")
        if i and max(a[-1][3], b[-1][3]) > min(at, bt):
            raise ArithmeticError("prior work not drained")
        if arm == "now":
            wa = wb = 0
        else:
            wb = decide(visible(b, bt))
            if arm in ("keep", "quit", "plain") and i >= e+2:
                wa = int(arm != "quit")
            else:
                wa = decide(visible(a, at, patch))
        if wa not in (0, 1) or wb not in (0, 1) or (not i and (wa or wb)):
            raise ArithmeticError("invalid choice")
        sa, sb = at + wa + setup, bt + wb
        if not (bt < at and sb < sa and (last is None or sb-last > pair.radius)):
            raise ArithmeticError("unexpected strike order or cross-cycle coupling")

        # Each drive pays only for an earlier retained pulse.
        db = sb + 1 + int(when_b is not None and sb - when_b <= lifetime)
        da = sa + 1 + 2 * int(when_a is not None and sa - when_a <= lifetime)
        a.append((at, wa, sa, da, da+pair.lag))
        b.append((bt, wb, sb, db, db+pair.lag))
        hit = sa-sb <= pair.radius
        hits.append(int(hit))
        last = sa
        when_a = when_b = sa if hit else None
        if i == e:
            # The mark can be intervened on after completion and before reuse.
            # Neither tool reads it in that open interval.
            if arm == "cool":
                when_a = None
            elif arm == "body":
                if donor.a[i][2] != sa:
                    raise ArithmeticError("donor changed the focal strike")
                when_a = sa if donor.hits[i] else None
            elif arm == "other":
                when_b = None
    return Run(tuple(a), tuple(b), tuple(hits))
