"""Standalone study decoder. Only class numbers and current reports are received.

Run with a stream of JSON lines. "open" starts a batch of independent states.
"show" sends at most one currently revealed edge per state. Indices of states
start at zero, positions of Y at one. "1" means some completion still exists.
"""

from functools import lru_cache
import json
import sys


def extend(f, level, state, digit):
    """Pair of output-word sets with last input zero or one, low bit first."""
    low, high = state
    shift = 1 << (level-1)
    a = (low << (shift*(f & 1))) | (high << (shift*((f >> 2) & 1)))
    b = (low << (shift*((f >> 1) & 1))) | (high << (shift*((f >> 3) & 1)))
    return (a if digit != "1" else 0, b if digit != "0" else 0)


def image(f, cells):
    state = (int(cells[0] != "1"), int(cells[0] != "0"))
    for k, digit in enumerate(cells[1:], 1):
        state = extend(f, k, state, digit)
    return state[0] | state[1]


@lru_cache(maxsize=128)
def dictionary(f, n):
    states = {(1, 0), (0, 1), (1, 1)}
    for k in range(1, n):
        states = {extend(f, k, pair, d) for pair in states for d in "?01"}
    return tuple(sorted({a | b for a, b in states}))


@lru_cache(maxsize=128)
def restriction(n, position, value):
    return sum(1 << y for y in range(1 << (n-1)) if (y >> (position-1)) & 1 == value)


class Reader:
    def __init__(self):
        self.states = []

    def feed(self, packet):
        if type(packet) is not dict or len(packet) != 1:
            raise ValueError("expected exactly one operation")
        if "open" in packet:
            batch = packet["open"]
            if type(batch) is not list or not batch:
                raise ValueError("empty message")
            states = []
            for msg in batch:
                if (type(msg) is not list or len(msg) != 3
                        or any(type(x) is not int for x in msg)):
                    raise ValueError("expected f, n and class")
                f, n, code = msg
                if not 0 <= f < 16 or not 2 <= n <= 9:
                    raise ValueError("unsupported function or width")
                book = dictionary(f, n)
                if not 0 <= code < len(book):
                    raise ValueError("invalid class")
                states.append((n, book[code]))
            self.states = states
        elif "show" in packet and self.states:
            updates = packet["show"]
            if type(updates) is not list:
                raise ValueError("bad update batch")
            changed = {}
            for item in updates:
                if (type(item) is not list or len(item) != 3
                        or any(type(x) is not int for x in item)):
                    raise ValueError("expected index, position and bit")
                i, pos, bit = item
                if i in changed or not 0 <= i < len(self.states):
                    raise ValueError("bad or repeated state index")
                n, current = self.states[i]
                if not 1 <= pos < n or bit not in (0, 1):
                    raise ValueError("invalid report")
                changed[i] = n, current & restriction(n, pos, bit)
            for i, entry in changed.items():
                self.states[i] = entry
        else:
            raise ValueError("start with open, then use show")
        return "".join("1" if possible else "0" for _, possible in self.states)


if __name__ == "__main__":
    reader = Reader()
    for line in sys.stdin:
        print(reader.feed(json.loads(line)), flush=True)
