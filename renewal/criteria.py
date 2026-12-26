"""Scoring definitions only. No allocator, participant, weather or world writer."""
from dataclasses import dataclass
from loam.surface import require

LEFT = frozenset({58, 59, 69})  # unique to historical trial 3
RIGHT = frozenset({74, 76})    # unique to trial 4, omitting the visible cue
CUES = frozenset({78, 80})
HIDDEN = LEFT | RIGHT | CUES
BLOCKS, THRESHOLD = 24, 17


def score(openings):
    points = tuple(openings)
    require(all(type(p) is int and 0 <= p < 100 for p in points)
            and len(points) == len(set(points)) <= 50, 'invalid terminal selection')
    return 2*len(LEFT.intersection(points)) - 3*len(RIGHT.intersection(points))


@dataclass(frozen=True)
class Pair:
    third: int
    fourth: int

    def __post_init__(self):
        possible = {2*i-3*j for i in range(4) for j in range(3)}
        require(all(type(n) is int and n in possible for n in (self.third, self.fourth)),
                'invalid readout')

    @property
    def difference(self):
        return self.third - self.fourth

    @property
    def oriented(self):
        return self.third > 0 > self.fourth


@dataclass(frozen=True)
class Readout:
    live2: Pair
    live4: Pair
    early2: Pair
    early4: Pair
    late4: Pair

    def margins(self):
        return (self.live2.difference-self.early2.difference,
                self.live4.difference-self.early4.difference,
                self.live4.difference-self.late4.difference)

    def passes(self):
        return self.live2.oriented and self.live4.oriented and min(self.margins()) > 0


def decide(by_block):
    require(set(by_block) == set(range(1, BLOCKS+1))
            and all(type(i) is int and isinstance(row, Readout) for i, row in by_block.items()),
            'incomplete or invalid blocks')
    total = sum(row.passes() for row in by_block.values())
    return total, total >= THRESHOLD
