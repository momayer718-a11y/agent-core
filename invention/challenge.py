"""A strong null: use the proof obligations themselves to get a next question."""

from .proof import FrontierLimit, maximal_safe
from .trial import Limit


def gap_only(items, ask):
    full = (1 << len(items)) - 1
    positive = set()
    negative = {0}

    def render(x):
        return tuple(a for i, a in enumerate(items) if x & (1 << i))

    while True:
        # The proposal is simply the inclusion-minimal part of the evidence.
        # A proof checker can stream its missing checks as long as it stays
        # the same. No learning, speculative steps or analysis of the fixtures.
        try:
            frontier = maximal_safe(full, positive)
        except FrontierLimit as error:
            raise Limit("verifier space") from error
        for q in frontier:
            if q in negative:
                continue
            if ask([render(q)])[0]:
                positive = {x for x in positive if x & q != q}
                positive.add(q)
                break
            negative.add(q)
        else:
            return [render(q) for q in sorted(positive)]
