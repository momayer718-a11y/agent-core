"""A synthetic pinhole screen. No hardware, simulator bindings, or I/O."""

from dataclasses import dataclass
from itertools import product
from random import Random

ACTIONS = tuple(f"k{i}" for i in range(8))
REST = "rest"
POSITIONS = (-64, -48, -32, -16, 16, 32, 48, 64)
CENTRES = (-24, -16, 16, 24)
MARKS = (-16, 16, 0)
GLYPHS = ("c", "h", "b", "p")

# Each pair is (horizontal mark displacement, aperture displacement).
SIM = ((0, 0),)
AUDIT = ((1, 0),)
FIT = ((0, -1), (0, 1))
CHECK = ((-1, 0),)
CHALLENGE = ((2, 0),)
TEST = ((-1, 1), (1, -1), (-2, 1), (2, -1))

Front = tuple[str, int]
Key = tuple[Front, int]
Views = tuple[str, ...]
Readings = tuple[int, ...]


@dataclass(frozen=True)
class Card:
    panel: int
    inks: tuple[int, int, int]
    dx: int
    ds: int

    def truth(self, goal: int) -> int:
        # The two target inks are assigned before any measurements.
        return self.inks[goal]


def cards(offsets):
    for panel, (dx, ds), a, b, n in product(
        range(len(CENTRES)), offsets, range(2), range(2), range(4)
    ):
        yield Card(panel, (a, b, n), dx, ds)


@dataclass(frozen=True)
class Rig:
    positions: tuple[int, ...]
    inverted: bool = False
    sealed: bool = False
    glyphs: tuple[str, ...] = GLYPHS

    @classmethod
    def shuffled(cls, seed: int):
        return cls(tuple(Random(seed).sample(POSITIONS, len(ACTIONS))))

    def read(self, card: Card, action: str) -> int:
        camera = 0 if action == REST else self.positions[ACTIONS.index(action)]
        centre = CENTRES[card.panel] + card.ds
        # At depth 1 the ray joins the midpoint of the sensor at depth 0
        # and the ink at depth 2. The slot has half-width 2.5.
        if not self.sealed:
            for x, ink in zip(MARKS, card.inks, strict=True):
                if abs(camera + x + card.dx - 2 * centre) <= 5:
                    return ink ^ int(self.inverted)
        return -1

    def front(self, card: Card) -> Front:
        return self.glyphs[card.panel], self.read(card, REST)

    def measure(self, card: Card, views: Views) -> Readings:
        return tuple(self.read(card, view) for view in views)
