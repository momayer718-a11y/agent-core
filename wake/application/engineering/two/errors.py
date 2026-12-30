"""Enumerate masked, mislabeled and absent observations in the rotation log."""

import itertools
import json
import math
from unittest import TestCase

from rotation import actual, outcome, partitions, replies, rotations

CHECK = TestCase()


def _count_unique(messages, width, erase, flip):
    """Count cases for one fixed noise model, including all error locations."""
    total = unique = 0
    for missing in itertools.combinations(range(width), erase):
        mask = sum(1 << k for k in missing)
        changes = [0] if not flip else [1 << k for k in range(width) if not mask & (1 << k)]
        owners = {}
        for original in messages:
            for error in changes:
                heard = (original ^ error) & ~mask
                if owners.setdefault(heard, original) != original:
                    owners[heard] = None
                total += 1
        # For a fixed original, distinct unmasked single flips cannot collide.
        unique += sum(v is not None for v in owners.values())
    CHECK.assertEqual(total, len(messages) * math.comb(width, erase)
                      * (width - erase if flip else 1))
    return {"cases": total, "unique": unique}


def _tie(worlds, messages):
    for i, j in itertools.combinations(range(len(messages)), 2):
        a, b = messages[i], messages[j]
        difference = a ^ b
        if difference.bit_count() == 4:
            positions = [q for q in range(difference.bit_length()) if difference & (1 << q)]
            received = a ^ (1 << positions[0]) ^ (1 << positions[1])
            CHECK.assertEqual((received ^ b).bit_count(), 2)
            return {"worlds": [list(worlds[i]), list(worlds[j])],
                    "flip_in_first": positions[:2], "flip_in_second": positions[2:]}
    return None


def run(n: int) -> dict:
    orders, worlds = rotations(n), list(partitions(n))
    messages = [sum(outcome(w, order) << (n * i) for i, order in enumerate(orders))
                for w in worlds]
    # A skipped singleton leaves a genuinely absent block, but the other
    # returns are identical to the run in which only its reply was lost.
    row = orders[0]
    hidden = n // 2
    observed = [replies(row, actual(row, row, skip=p)) for p in (None, hidden)]
    obscured = [word[:hidden] + "?" + word[hidden + 1:] for word in observed]
    CHECK.assertEqual(*obscured)
    CHECK.assertNotEqual(*observed)
    return {"erase_three": _count_unique(messages, n * n, 3, False),
            "one_bad": _count_unique(messages, n * n, 0, True),
            "erase_one_bad_one": _count_unique(messages, n * n, 1, True),
            "two_bad_tie": _tie(worlds, messages), "singleton_visible": obscured}


if __name__ == "__main__":
    print(json.dumps(run(4), sort_keys=True, indent=2))
