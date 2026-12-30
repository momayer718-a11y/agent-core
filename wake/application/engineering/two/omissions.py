"""Single missing rotation, missing acknowledgements and two observational twins."""

import itertools
import json
from collections import Counter
from unittest import TestCase

from learn import contexts
from rotation import actual, masks, outcome, partitions, replies, rotations

CHECK = TestCase()


def _cycles(arrow: dict) -> tuple:
    """Canonical labels, one per cycle of a permutation."""
    labels = [None] * len(arrow)
    for i in range(len(arrow)):
        j = i
        while labels[j] is None:
            labels[j] = i
            j = arrow[j]
    return tuple(labels)


def recover(history: list[tuple]) -> tuple | None:
    """Decode a complete circular schedule with at most one whole row missing.

    A one-step shift removes the leading port from its old winning position.
    Its group supplies the one replacement. Singletons replace themselves.
    """
    ring = history[0][0]
    n = len(ring)
    wins = {order[0]: first for order, first in history}
    k = history[0][1].bit_count()
    if len(wins) < n - 1 or any(first.bit_count() != k for first in wins.values()):
        return None
    fixed = {}
    for x, y in zip(ring, ring[1:] + ring[:1]):
        if x in wins and y in wins:
            kept = wins[x] & ~(1 << x)
            replacement = wins[y] & ~kept
            if replacement.bit_count() != 1:
                return None
            fixed[x] = replacement.bit_length() - 1
    sources = sorted(set(ring) - fixed.keys())
    images = sorted(set(ring) - set(fixed.values()))
    if len(sources) != len(images):
        return None
    possible = []
    for permutation in itertools.permutations(images):
        labels = _cycles(fixed | dict(zip(sources, permutation)))
        if len(set(labels)) == k and all(outcome(labels, row) == w for row, w in history):
            possible.append(labels)
    return possible[0] if len(possible) == 1 else None


def _missing_rounds(patterns: list, n: int, width: int) -> dict:
    unique = ambiguous_sets = worst = 0
    omissions = list(itertools.combinations(range(n), width))
    for absent in omissions:
        counts = Counter(tuple(x for i, x in enumerate(p) if i not in absent) for p in patterns)
        unique += sum(v == 1 for v in counts.values())
        ambiguous_sets += max(counts.values()) > 1
        worst = max(worst, max(counts.values()))
    return {"sets": len(omissions), "sets_allowing_ambiguity": ambiguous_sets,
            "world_cases": len(omissions) * len(patterns), "unique": unique,
            "largest_family": worst}


def _distance(patterns: list, n: int) -> dict:
    """Support of the difference = positions that must all be erased to collide."""
    supports = Counter()
    for a, b in itertools.combinations(patterns, 2):
        difference = sum((x ^ y) << (i * n) for i, (x, y) in enumerate(zip(a, b)))
        supports[difference] += 1
    distance = min(mask.bit_count() for mask in supports)
    closest = [mask for mask in supports if mask.bit_count() == distance]
    return {"min_changed_replies": distance, "minimal_size_erasure_sets": len(closest),
            "pairs_at_minimum": sum(supports[mask] for mask in closest)}


def analyze(n: int) -> dict:
    orders = rotations(n)
    worlds = list(partitions(n))
    patterns = [tuple(outcome(world, row) for row in orders) for world in worlds]
    complete = joined = indistinguishable = distinguishable = 0
    for world, pattern in zip(worlds, patterns):
        for missing, row in enumerate(orders):
            history = [(o, w) for i, (o, w) in enumerate(zip(orders, pattern)) if i != missing]
            decoded = recover(history)
            if decoded is None or masks(decoded) != masks(world):
                raise RuntimeError("one missing row not recovered")
            complete += 1
            joined += tuple(x[3] for x in contexts(history)) == masks(world)
            for port in row:
                # The scheduled port is known in either case. Its return is absent.
                hidden = ~(1 << port)
                expected = [pattern[missing] & hidden, outcome(world, row, port) & hidden]
                candidates = [outcome(decoded, row) & hidden, outcome(decoded, row, port) & hidden]
                for cause, record in enumerate(expected):
                    allowed = [i for i, guess in enumerate(candidates) if guess == record]
                    CHECK.assertIn(cause, allowed)
                    CHECK.assertEqual(len(allowed), 1 + int(expected[0] == expected[1]))
                if expected[0] == expected[1]:
                    indistinguishable += 1
                else:
                    distinguishable += 1
    return {"lost_one": _missing_rounds(patterns, n, 1),
            "lost_two": _missing_rounds(patterns, n, 2),
            "one_row_cycle_recovered": complete, "one_row_joined_exact": joined,
            "erased_replies": _distance(patterns, n),
            "silent_step_pairs": {"same": indistinguishable, "different": distinguishable}}


def witnesses() -> dict:
    """Real file operations, not just a simulated receiver."""
    forward = (0, 1, 2, 3)
    challenge = (0, 2, 1, 3)
    pairs = ((0, 1, 0, 1), (0, 1, 1, 0))
    shared, separate = (0, 0, 0, 0), (0, 1, 2, 3)

    def sequence(world, orders, fanout=False):
        return [replies(row, actual(world, row, neighbor=fanout)) for row in orders]

    both = [forward, forward[::-1]] * 2
    mirror = [sequence(world, both) for world in pairs]
    CHECK.assertEqual(mirror[0], mirror[1])
    different = [sequence(world, [challenge])[0] for world in pairs]
    CHECK.assertNotEqual(*different)
    first = sequence(shared, rotations(4))
    CHECK.assertEqual(first, sequence(separate, rotations(4), True))
    other = [sequence(shared, [challenge])[0], sequence(separate, [challenge], True)[0]]
    CHECK.assertNotEqual(*other)
    silent = []
    for missing in forward:
        records = []
        for skip in (None, missing):
            observed = list(replies(forward, actual(pairs[0], forward, skip=skip)))
            observed[missing] = "?"
            records.append("".join(observed))
        silent.append(records)
    CHECK.assertNotEqual(*silent[0])
    CHECK.assertNotEqual(*silent[1])
    CHECK.assertEqual(*silent[2])
    CHECK.assertEqual(*silent[3])
    return {"challenge": list(challenge),
            "mirror_twins": {"common": mirror[0], "test": different},
            "neighbor_twins": {"common": first, "test": other},
            "silent_examples": silent}


if __name__ == "__main__":
    print(json.dumps({"development": analyze(4), "witnesses": witnesses()},
                     indent=2, sort_keys=True))
