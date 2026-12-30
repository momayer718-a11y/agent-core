"""Blind local-clock reader. No simulator, true offsets, gate or future requests.

Each input batch contains only rows newly arrived at collector time before-1.
Columns 0..3 denote A, B, M and Y. An emitted integer mask has bits for
A, B, AND, OR and M respectively. No output grants permission or executes work.
"""

from functools import lru_cache
import json
import sys

SYMBOLS = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


@lru_cache(maxsize=32768)
def shifts(zeros, ones, offsets):
    return tuple((zeros >> k, ones >> k) for k in range(3) if (offsets >> k) & 1)


def agree(inputs, y0, y1):
    return any(not ((low & y1) | (high & y0)) for low, high in inputs)


@lru_cache(maxsize=65536)
def choices(a, b, common, output):
    """The physical instant is stored at bit t+4 after applying a clock shift."""
    left, right, refs = shifts(*a), shifts(*b), shifts(*common)
    mask = 0
    for y0, y1 in shifts(*output):
        if agree(left, y0, y1):
            mask |= 1
        if agree(right, y0, y1):
            mask |= 2
        if agree(refs, y0, y1):
            mask |= 16
        for a0, a1 in left:
            for b0, b1 in right:
                # A missing value can be filled either way at its own instant.
                if not ((a0 | b0) & y1 or a1 & b1 & y0):
                    mask |= 4
                if not ((a1 | b1) & y0 or a0 & b0 & y1):
                    mask |= 8
        if mask == 31:
            return mask
    return mask


def pick(left, right):
    return 1 if left > right else 2 if right > left else 3


class Board:
    def __init__(self):
        self.rows = [[0, 0, 7] for _ in range(4)]
        self.last = [-1, -1]

    def commit(self, seen, batch):
        for col, local, bit in batch:
            # Offset k-1 shifts (stamp-100) to the event time. Keep only
            # offsets that can explain all arrival lags in the declared range.
            delta = seen-local+100
            cell = self.rows[col]
            cell[2] &= sum(1 << k for k in range(3) if 0 <= delta+k-1 <= 3)
            if not cell[2]:
                raise ValueError("readings violate the declared clock bounds")
            flag = 1 << (local-100+5)
            if (cell[0] | cell[1]) & flag:
                raise ValueError("duplicate reading")
            cell[bit] |= flag
            if col < 2 and bit:
                self.last[col] = seen
        local_mask = choices(*(tuple(row) for row in self.rows))
        literal_mask = choices(*((lo, hi, 2) for lo, hi, _ in self.rows))
        clocks = sum(row[2] << (3*i) for i, row in enumerate(self.rows))
        most = pick(self.rows[0][1].bit_count(), self.rows[1][1].bit_count())
        return (local_mask, literal_mask, clocks, pick(*self.last), most)


def serve():
    boards = []
    previous = 0
    for line in sys.stdin:
        packet = json.loads(line)
        if "open" in packet:
            boards = [Board() for _ in range(packet["open"])]
            previous = 0
            response = len(boards)
        else:
            if not boards or packet["before"] != previous+1:
                raise ValueError("nonconsecutive collector cut")
            response = [b.commit(previous, batch)
                        for b, batch in zip(boards, packet["batches"], strict=True)]
            previous += 1
        print(json.dumps(response, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    serve()
