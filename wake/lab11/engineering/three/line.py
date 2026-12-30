"""Synthetic work only. The physical process does not read any prediction."""

from itertools import combinations

LANES = ("elm", "fir", "oak", "yew")
EXTRA = "new"
PAIRS = tuple(combinations(LANES, 2))
SITES = ("seats", "stock")


class Shift:
    """Two seats per desk, or one initial unit of stock per bin."""

    def __init__(self, site, first, later, spare=False):
        self.site = site
        self.bins = {}
        for q in LANES:
            if site == "seats":
                room = ["place"] * (2 + int(spare))
                if q in first:
                    room.pop()
                if q in later:
                    room.pop()
            elif site == "stock":
                room = ["unit"] * (1 + int(spare))
                if q in first:
                    room.append("unit")
                if q in later:
                    room.pop()
            else:
                raise ValueError("Unknown plant")
            self.bins[q] = room

    def work(self, query, close=False):
        if query == EXTRA:
            return "visitor"
        if close:
            self.bins[query].clear()
        if self.bins[query]:
            return self.bins[query].pop() + "-" + query
        return "wait-" + query


def ordinary(site):
    # Historic assignment is specified before any responses, not selected
    # retrospectively by how those responses turned out.
    for first in PAIRS:
        eligible = tuple(k for k in LANES if k not in first) if site == "seats" else first
        for count in range(3):
            for later in combinations(eligible, count):
                for carried in first:
                    plant = Shift(site, first, later)
                    yield dict(early=list(first), late=list(later), visible=carried,
                               returns=[[q, plant.work(q)] for q in LANES])
