"""Include motor distance without being told the device or its distance."""

from bisect import bisect_left, bisect_right
from pathlib import Path
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learning import ticks
from observer import serve


class Motion(NamedTuple):
    amount: int

    def key(self):
        return "m" + str(self.amount)

    def expected(self, y, clock, e):
        # A release requires a stroke at e. All departures with the
        # corresponding prior meter level return together, even after a stop.
        if clock[e] == (clock[e - 1] if e else 0):
            return 0
        level = clock[e] - self.amount
        if level < 1:
            return None
        i = bisect_left(clock, level, 0, e)
        j = bisect_right(clock, level, i, e)
        return sum(y[i:j])

    def active(self, y, clock):
        start = bisect_right(clock, clock[-1] - self.amount)
        return sum(y[start:])

    def rank(self, old_length, old_turns):
        return self.amount * old_length


def mixed(length, turns):
    return ticks(length, turns) + [Motion(i) for i in range(1, turns // 4 + 1)]


if __name__ == "__main__":
    serve(mixed)
