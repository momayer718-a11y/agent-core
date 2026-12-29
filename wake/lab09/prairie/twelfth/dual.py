"""An edge account of the dynamics, with no raw spins or site registers."""
from dataclasses import dataclass


def edge_value(a, b):
    # Decode fields directly from two integers at the comparison boundary.
    return (((a // 30) ^ (b // 30)) & 1,
            ((a // 15) ^ (b // 15)) & 1,
            (a // 3 + b // 3) % 5, (a+b) % 3)


@dataclass
class Edges:
    cargo: dict
    marks: set
    stamp: list
    live: list

    @classmethod
    def project(cls, cells):
        h, m = {}, set()
        for i, row in enumerate(cells):
            nex = cells[(i+1) % len(cells)]
            if row[0] == nex[0]:
                h[i] = edge_value(row[4], nex[4])
            if row[1] == nex[1]:
                m.add(i)
        return cls(h, m, [c[2] for c in cells], [c[3] for c in cells])

    def check_neighborhood(self, j, cells):
        n = len(cells)
        for i in ((j-1) % n, j):
            a, b = cells[i], cells[(i+1) % n]
            assert (i in self.marks) == (a[1] == b[1])
            assert self.cargo.get(i) == (edge_value(a[4], b[4]) if a[0] == b[0] else None)
        assert (self.stamp[j], self.live[j]) == cells[j][2:4]

    def tick(self, j, sign, gated=False):
        n = len(self.live)
        i = (j-1) % n
        left = self.cargo.get(i)
        right = self.cargo.get(j)
        if not left and not right:
            return "idle"
        if left and right:
            del self.cargo[i], self.cargo[j]
            return "pair"
        here, there = (i, j) if left else (j, i)
        d, c, mode, selector = self.cargo[here]
        lead = (here+d) % n
        if lead != j:
            if gated and (here not in self.marks or
                          (mode >= 3 and self.stamp[lead] == c)):
                return "idle"
            self.cargo[here] = (d, c, mode, (selector+1) % 3)
            return "prepare"

        del self.cargo[here]
        event = "pass"
        erase = None if mode == 4 else set(i for i in (0, 1) if mode & (1 << i))
        if here in self.marks:
            faithful = self.stamp[j] == c
            vote = erase in ({0}, {1})
            if selector == 0 and (vote or not faithful):
                self.marks.symmetric_difference_update([here, there])
                outgoing = next(iter(erase)) if faithful else d
                prediction = self.stamp[(there + outgoing) % n] ^ int(not faithful)
                self.cargo[there] = outgoing, prediction, 0, 0
                return "judge" if faithful else "chase"
            self.stamp[j] = c = [0, 0, 1][selector]
            if faithful and erase in (None, {0, 1}):
                erase = set()
                event = "count"
            else:
                erase = None
                event = "clear" if faithful else "heal"
        if erase is None:
            self.live[j] = 1
            mode = 4
        else:
            if self.live[j] and sign not in erase:
                self.live[j] = 0
                erase.add(sign)
            mode = sum(1 << i for i in erase)
        self.cargo[there] = d, c, mode, 0
        return event
