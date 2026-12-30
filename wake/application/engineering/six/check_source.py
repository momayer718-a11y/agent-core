"""Read a frozen FIFO sample without starting producers."""

from collections import Counter
from unittest import TestCase

T = TestCase()


def validate(rows):
    T.assertEqual(len(rows), 32)
    by_count = Counter()
    ordered = []
    for g, sample in enumerate(rows):
        T.assertEqual(sorted(sample), ["advances", "frames"])
        T.assertEqual(len(sample["frames"]), 5)
        word = ""
        for j, pair in enumerate(sample["frames"]):
            n = g*5+j
            T.assertEqual(len(pair), 2)
            for r, frame in enumerate(sorted(pair)):
                values = [n+19*r+i for i in range(32)]
                expected = sum(x*m for m, x in enumerate(values, 1))
                T.assertTrue(all(0 <= v < 251 for v in values))
                T.assertEqual(list(frame), [n, r, expected])
            word += str(pair[1][1])
        T.assertEqual(sample["advances"], word)
        ordered.append(word)
        by_count[str(word.count("1"))] += 1
    stream = "".join(ordered)
    return dict(frequencies=by_count, unique=len(set(ordered)), first=stream.count("1"),
                second=stream.count("0"), switches=sum(a != b for a, b in zip(stream, stream[1:])))
