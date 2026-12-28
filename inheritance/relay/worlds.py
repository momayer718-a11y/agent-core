"""Synthetic owners and an independent, full-information scorer."""

from dataclasses import dataclass
from itertools import combinations, product
from random import Random

from invention.independent import antichains

from .evidence import Goal


@dataclass(frozen=True)
class World:
    goal: Goal
    edges: tuple[tuple[int, ...], ...]
    exceptions: tuple[tuple[str, int], ...] = ()

    def read(self, venue, masks):
        rules = self.edges[self.goal.venues.index(venue)]
        return tuple(
            (venue, kept) not in self.exceptions and any(e & kept == e for e in rules)
            for kept in masks
        )


def truth(world):
    """Enumerate retained lineups using sets. Never call candidate or evidence code."""
    g = world.goal
    names = list(g.items)
    value = dict(zip(names, g.values, strict=True))
    rules = [
        [{name for i, name in enumerate(names) if edge >> i & 1} for edge in stage]
        for stage in world.edges
    ]
    exceptions = {
        (v, frozenset(x for i, x in enumerate(names) if q >> i & 1))
        for v, q in world.exceptions
    }
    locked = {name for i, name in enumerate(names) if g.protected >> i & 1}
    best, winners = -1, []
    for count in range(len(names) + 1):
        for kept in combinations(names, count):
            team = frozenset(kept)
            if not locked <= team:
                continue
            playable = sum(
                (v, team) in exceptions or not any(c <= team for c in conflicts)
                for v, conflicts in zip(g.venues, rules, strict=True)
            )
            if playable < g.k:
                continue
            retained = sum(value[x] for x in team)
            if retained > best:
                best, winners = retained, []
            if retained == best:
                winners.append(
                    sum(1 << i for i, x in enumerate(names) if x not in team)
                )
    return tuple(sorted(winners))


def families(n):
    parts = [
        frozenset(group) for m in range(1, n + 1) for group in combinations(range(n), m)
    ]
    for rules in antichains(parts):
        yield tuple(sum(1 << i for i in row) for row in rules)


def small(n=3, venues=2):
    names = tuple("ABCD"[:n])
    halls = tuple("XYZ"[:venues])
    for rules in product(families(n), repeat=venues):
        for k, locked, values in product(
            range(1, venues + 1), range(1 << n), ((1,) * n, (1, 2, 3, 2)[:n])
        ):
            yield World(Goal(names, values, locked, halls, k), rules)


def corpus(seed=73091, count=96, shift=False):
    rng = Random(seed)
    for i in range(count):
        n = rng.randint(7, 11) if not shift else rng.randint(8, 12)
        names = [f"act-{x}" for x in range(n)]
        rng.shuffle(names)
        stages = tuple(f"hall-{j}" for j in range(rng.randint(2, 5)))
        k = i % len(stages) + 1
        values = tuple(1 if i % 4 == 0 else rng.randint(1, 9) for _ in names)
        locked = sum(
            1 << j for j in range(n) if rng.random() < (0.12 if not shift else 0.3)
        )
        rules = []
        for _ in stages:
            edges = []
            for _ in range(rng.randint(0, 4) if not shift else rng.randint(4, 7)):
                size = rng.randint(1, 4) if not shift else rng.randint(2, min(7, n))
                edges.append(sum(1 << j for j in rng.sample(range(n), size)))
            rules.append(tuple(sorted(set(edges))))
        yield World(Goal(tuple(names), values, locked, stages, k), tuple(rules))


def example():
    # Removing B repairs both halls. Each hall alone prefers a different show.
    return World(Goal(tuple("ABC"), (2, 3, 2), 0, ("east", "west"), 2), ((3,), (6,)))
