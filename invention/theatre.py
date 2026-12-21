"""Synthetic rehearsals. Only the host has access to these fixtures."""

from dataclasses import dataclass
from random import Random

REGULAR = (
    "clear",
    "one",
    "four_alone",
    "pair",
    "two_pairs",
    "triple",
    "star",
    "ring",
    "shared_three",
    "mixed",
    "three_triples",
    "five_fours",
)
SHIFT = (
    "seven_alone",
    "wide",
    "six_overlap",
    "seven_triples",
    "wide_overlap",
    "many_pairs",
    "longer_list",
    "six_cycle",
)


def bits(xs):
    return sum(1 << i for i in set(xs))


def canonical(rows):
    masks = set(rows)
    if 0 in masks:
        raise ValueError("empty conflict")
    return tuple(
        sorted(x for x in masks if not any(y != x and x & y == y for y in masks))
    )


@dataclass(frozen=True)
class World:
    label: str
    items: tuple
    truth: tuple

    def names(self, group):
        return tuple(k for i, k in enumerate(self.items) if group & (1 << i))

    def read(self, masks):
        # Only simulated physical observations depend on the fixtures.
        return tuple(
            any(edge & query == edge for edge in self.truth) for query in masks
        )


def layout(name):
    def rows(k, width):
        return [range(width * i, width * (i + 1)) for i in range(k)]

    def cycle(n):
        return [(i, (i + 1) % n) for i in range(n)]

    return {
        "clear": [],
        "one": [(0,)],
        "four_alone": rows(4, 1),
        "pair": [(0, 1)],
        "two_pairs": [(0, 1), (2, 3), (1, 2, 3)],
        "triple": [(0, 1, 2)],
        "star": [(0, i) for i in range(1, 6)],
        "ring": cycle(5),
        "shared_three": [(0, 1, 2, i) for i in range(3, 8)],
        "mixed": [(0,), (1, 2), (3, 4, 5), (1, 5, 6, 7)],
        "three_triples": rows(3, 3),
        "five_fours": rows(5, 4),
        "seven_alone": rows(7, 1),
        "wide": [range(11)],
        "six_overlap": [(i, 6, i + 7) for i in range(6)],
        "seven_triples": rows(7, 3),
        "wide_overlap": [range(8), range(3, 11), range(5, 13)],
        "many_pairs": rows(8, 2),
        "longer_list": [(0, 50, 110), (1, 71, 115)],
        "six_cycle": cycle(6),
    }[name]


def make(label, profile, n, seed):
    rng = Random(seed)
    ids = list(range(n))
    rng.shuffle(ids)
    names = tuple(f"play-{x:08x}" for x in rng.sample(range(2**30), n))
    rows = canonical(bits(ids[i] for i in row) for row in layout(profile))
    return World(label, names, rows)


def suite(phase):
    seed = {"dev": 7200, "test": 44000, "shift": 78000}[phase]
    profiles = SHIFT if phase == "shift" else REGULAR
    widths = {"dev": (32, 48), "test": (24, 32, 48, 80) * 2, "shift": (24, 32, 48, 80)}[
        phase
    ]
    for i, profile in enumerate(profiles):
        for j, size in enumerate(widths):
            n = 128 if profile == "longer_list" else size
            yield make(f"{phase}/{profile}/{j}", profile, n, seed + 100 * i + j)
