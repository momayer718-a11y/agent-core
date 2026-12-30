"""New jobs and a second process driven by the same work as a local station."""

from itertools import product
import sys

from experiment import experiment, output
from plant import ENGINES, LABELS, Plant, change
from score import require

MODES = ("clear", "names", "late", "gaps", "noise", "copy")


def words():
    yield from product(((0, 0), (4, 0), (0, 4)), repeat=5)
    for w in product(((0, 0), (2, 2)), repeat=5):
        if (2, 2) in w:
            yield w


class Transfer(Plant):
    def __init__(self, engine, station, start, word, mode):
        super().__init__(engine, 4 if mode == "copy" else station, start, word)
        self.mode = mode
        self.station = station
        self.reserve = 0

    def job(self, i):
        return self.start ^ (1, 1, 0, 1, 0, 0)[i % 6]

    def available(self, i, tick):
        if self.mode == "gaps" and i % 3:
            return -1
        return tick + (5 if self.mode == "late" else 0)

    def sensor(self, i, demand):
        if self.mode == "noise":
            return [b + int(side == i % 2) for side, b in enumerate(demand)]
        return demand

    def outside(self, i, q, idle, demand):
        if self.mode != "copy":
            return idle
        lag = self.reserve + idle
        self.reserve = change(self.engine, self.reserve, demand[self.station], q)
        return lag


def samples(engine, mode):
    for w in words():
        for start in range(2):
            for station in range(2 if mode == "copy" else 5):
                yield Transfer(engine, station, start, w, mode)


def measure(engine, mode):
    require(engine in ENGINES and mode in MODES, "sample")
    labels = ("Z.7", "08") if mode == "names" else LABELS
    result, batches = experiment(engine, samples(engine, mode), worker="consensus.py", length=11, labels=labels)
    require(result["groups"]["all"]["runs"] == (1096 if mode == "copy" else 2740), "sample size")
    return result, batches


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("supply engine and treatment")
    output(*measure(*sys.argv[1:3]), sys.argv[3:])
