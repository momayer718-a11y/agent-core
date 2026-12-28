"""Connect reviewed functions in memory. The world and the examiner remain with the host."""

from dataclasses import dataclass, field
from itertools import combinations, product

from invention.methods import oak
from invention.trial import queries

from . import repair
from .evidence import judge


class Missing(Exception):
    """No implementation of the requested dependency."""


def absent(*args):
    raise Missing("dependency removed")


def powerset(items, ask):
    """Slow, extensionally equivalent ancestor. No knowledge of the fixture."""
    groups = [x for n in range(1, len(items) + 1) for x in combinations(items, n)]
    edges = []
    for start in range(0, len(groups), 32):
        batch = groups[start : start + 32]
        for group, conflict in zip(batch, ask(batch), strict=True):
            if conflict and not any(edge.issubset(group) for edge in edges):
                edges.append(frozenset(group))
    return [tuple(x for x in items if x in edge) for edge in edges]


def local_answers(items, prices, protected, venues, k, ask, fix):
    """Control with access to *all* local ties, but unable to pose a new question."""
    choices = []
    for v in venues:

        def read(q, v=v):
            return ask(v, q)

        options = fix(items, prices, protected, read)
        if options:
            choices.append(options)
    unions = set()
    for crews in combinations(choices, k):
        for selected in product(*crews):
            unions.add(frozenset().union(*selected))
    # Selection and tie-breaking are deterministic even if hash randomization is on.
    loss = {s: sum(prices[x] for x in s) for s in unions}
    best = min(loss.values(), default=None)
    return sorted(tuple(x for x in items if x in s) for s in unions if loss[s] == best)


@dataclass
class Trace:
    world: object
    rows: list = field(default_factory=list)
    calls: int = 0
    fixes: int = 0
    discoveries: int = 0
    fault: bool = False

    def ask(self, venue, batch):
        if self.fault:
            raise ValueError("invalid prior call")
        self.fault = True
        if venue not in self.world.goal.venues:
            raise ValueError("bad venue")
        masks = queries(batch, self.world.goal.index)
        answers = self.world.read(venue, masks)
        self.calls += 1
        self.rows.extend((venue, m, y) for m, y in zip(masks, answers, strict=True))
        self.fault = False
        return answers


@dataclass(frozen=True)
class Outcome:
    answer: tuple | None
    verdict: str
    groups: int
    calls: int
    fixes: int
    discoveries: int


def run(
    world,
    planner,
    *,
    direct=False,
    ancestor=oak.solve,
    middle=repair.repair,
    monotone=True,
):
    g = world.goal
    trace = Trace(world)

    def discover(*args):
        trace.discoveries += 1
        return ancestor(*args)

    def fix(*args):
        trace.fixes += 1
        return middle(*args, discover)

    try:
        if planner is None:
            if len(g.venues) != 1:
                raise ValueError("not a single stage")
            output = fix(*g.inputs()[:3], lambda q: trace.ask(g.venues[0], q))
        elif direct:
            output = planner(*g.inputs(), trace.ask)
        else:
            output = planner(*g.inputs(), trace.ask, None if middle is None else fix)
        if trace.fault:
            raise ValueError("invalid call")
        answer = g.normalize(output)
        verdict = judge(g, trace.rows, answer, monotone=monotone)
    except Missing:
        answer, verdict = None, "missing"
    return Outcome(
        answer, verdict, len(trace.rows), trace.calls, trace.fixes, trace.discoveries
    )
