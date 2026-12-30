"""Frozen alternatives. The observer uses no holdout labels or job shapes."""

from itertools import permutations, product

from watch import Observer, serve


ADDED = ("cover", "demand")
EXTERNAL_LIMIT = 2


def words():
    varied = {"".join(w) for w in permutations("..hhuuvv")}
    same = {"".join(w) for w in product(".h", repeat=8)}
    if (len(varied), len(same), len(varied & same)) != (2520, 256, 0):
        raise ValueError("bad split")
    return iter(sorted(varied | same))


def pressure(histories):
    bins = {}
    for row in histories:
        counts = bins.setdefault(row["site"], {})
        out = 0
        for job, output in zip(row["requests"], row["output"], strict=True):
            if job == "1":
                counts[out] = counts.get(out, 0) + 1
            out += int(job) - int(output)
    if {max(v) for v in bins.values()} != {EXTERNAL_LIMIT}:
        raise ValueError("old pressure mismatch")
    return bins


class Revised(Observer):
    def __init__(self, model):
        super().__init__(model)
        self.cover = [3] * len(self.rules)
        self.external = 0

    def compare(self, rule, side, expected, actual):
        super().compare(rule, side, expected, actual)
        if expected > actual:
            self.cover[rule] &= ~(1 << side)

    def observe(self, request, packet):
        super().observe(request, packet)
        self.external += int(packet[0])

    def codes(self):
        prior = super().codes()
        cover = 0
        for side in self.cover:
            cover |= side
        demand = prior[0].lower()
        if self.orders - self.external >= EXTERNAL_LIMIT:
            demand = demand.upper()
        return prior + self.encode(cover) + demand


if __name__ == "__main__":
    serve(Revised)
