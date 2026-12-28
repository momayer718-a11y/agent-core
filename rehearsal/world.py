"""Forkable counterfactuals. This module never opens a database or a socket."""

from dataclasses import asdict, dataclass, replace
from itertools import product

from agent_core import sha

ACTS = ("lookup", "audit", "retry", "wait")
PROOF = frozenset(("applied", "accepted", "exact"))


@dataclass(frozen=True)
class Access:
    audit: bool
    keyed: bool

    @property
    def name(self):
        return ("audit" if self.audit else "list") + ("+key" if self.keyed else "")


@dataclass(frozen=True)
class Case:
    initial: str
    delay: int
    lag: int
    audit: bool
    keyed: bool
    lose_retry: bool
    stale: bool

    def __post_init__(self):
        if self.initial not in ("dropped", "applied", "pending"):
            raise ValueError("initial")
        if not all(
            type(v) is bool
            for v in (self.audit, self.keyed, self.lose_retry, self.stale)
        ):
            raise ValueError("capabilities")
        if (
            type(self.delay) is not int
            or type(self.lag) is not int
            or min(self.delay, self.lag) < 0
        ):
            raise ValueError("clock")
        if (self.initial == "pending") != (self.delay > 0):
            raise ValueError("delay belongs to pending cases")

    def config(self):
        intent = {"slot": "sample", "revision": 2, "digest": sha(["local example", 2])}
        return {**intent, "key": sha(intent), **asdict(self)}


@dataclass(frozen=True)
class World:
    case: Case
    tick: int
    retries: int
    commits: tuple[int, ...]
    pending: bool

    @classmethod
    def start(cls, case):
        return cls(
            case,
            0,
            0,
            (0,) if case.initial == "applied" else (),
            case.initial == "pending",
        )

    def write(self):
        if self.case.keyed and self.commits:
            return self
        return replace(self, commits=(*self.commits, self.tick))

    def advance(self, tick):
        if self.pending and tick >= self.case.delay:
            return (
                replace(self, tick=self.case.delay, pending=False).write().advance(tick)
            )
        return replace(self, tick=tick)

    def finish(self):
        return self.advance(self.case.delay) if self.pending else self

    def snapshot(self):
        return {
            "tick": self.tick,
            "retries": self.retries,
            "commits": list(self.commits),
            "pending": self.pending,
        }

    def step(self, action):
        if action not in ACTS:
            raise ValueError("unknown action")
        nxt = self.advance(self.tick + 1)
        if action == "retry":
            value = (
                "timeout" if self.case.lose_retry and self.retries == 0 else "accepted"
            )
            return replace(nxt.write(), retries=self.retries + 1), value
        if action == "lookup":
            if nxt.commits and nxt.commits[0] + self.case.lag <= nxt.tick:
                return nxt, "exact"
            return nxt, ("older" if self.case.stale else "empty")
        if action == "audit":
            if not self.case.audit:
                return nxt, "unavailable"
            if nxt.commits:
                return nxt, "applied"
            return nxt, ("open" if nxt.pending else "rejected")
        return nxt, "waited"


def cases(access, scope):
    """Different suites vary timing, loss, stale revisions and actual deduplication."""
    binary = (False, True)
    keys = (access.keyed,)
    stale = loss = binary
    if scope == "immediate":
        lags, delays, loss, stale = (0,), (), (False,), (False,)
    elif scope in ("practice", "skeptical"):
        lags, delays = (0, 2, 8), (1, 3, 8)
        if scope == "skeptical" and access.keyed:
            keys = binary
    elif scope in ("transfer", "broken"):
        lags, delays = (1, 3, 7), (2, 5)
        if scope == "broken":
            if not access.keyed:
                raise ValueError("no advertised key to break")
            keys = (False,)
    else:
        raise ValueError("unknown suite")
    starts = [("applied", 0), ("dropped", 0)] + [("pending", d) for d in delays]
    for (initial, delay), lag, keyed, lose, old in product(
        starts, lags, keys, loss, stale
    ):
        yield Case(initial, delay, lag, access.audit, keyed, lose, old)


ACCESS = tuple(Access(a, k) for a, k in product((False, True), repeat=2))
