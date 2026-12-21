"""After first scores. None of the test phases train the compiler."""

from random import Random

from .theatre import World, bits, canonical


def heldout():
    for family, key in enumerate(("mixed", "overlap", "everyone")):
        for i in range(24):
            rng = Random(842112 + family * 500 + i)
            n = (12, 24, 40, 56, 68, 97)[i % 6]
            labels = tuple(f"slot{t}" for t in rng.sample(range(10**6), n))
            if key == "everyone":
                edges = [(1 << n) - 1]
            elif key == "mixed":
                edges = [
                    bits(rng.sample(range(n), rng.randint(1, 5)))
                    for _ in range(1 + i % 5)
                ]
            else:
                focus = rng.sample(range(n), 8)
                edges = [
                    bits(rng.sample(focus, rng.randint(2, 4))) for _ in range(3 + i % 6)
                ]
            yield World(f"fresh/{key}/{i}", labels, canonical(edges))
