"""Rebuild the allowed rows by laying contiguous tick ranges on a calendar."""

from itertools import product, combinations_with_replacement


def reference():
    calendar = range(6)
    for a, ready, s, d, known in combinations_with_replacement(calendar, 5):
        if s == d:
            continue
        spans = [range(a, ready), range(ready, s), range(s, d), range(d, known), range(a, d)]
        counts = [sum(t in portion for t in calendar) for portion in spans]
        yield (a, counts[0], s, d, known), counts


def check(parts):
    valid = dict(reference())
    rejects = 0
    for sample in product(range(6), repeat=5):
        try:
            result = parts({"x": list(sample)})
        except ValueError:
            if sample in valid:
                raise
            rejects += 1
            continue
        if sample not in valid or result != {"jobs": {"x": valid[sample]}, "total": valid[sample],
                                            "worst": valid[sample][-1], "end": sample[3]}:
            raise ArithmeticError(("single job", sample, result))
    pairs = 0
    for a, b in product(valid, repeat=2):
        combined = parts({"x": list(a), "y": list(b)})
        expected = {"jobs": {"x": valid[a], "y": valid[b]},
                    "total": list(map(sum, zip(valid[a], valid[b]))),
                    "worst": max(valid[a][-1], valid[b][-1]), "end": max(a[3], b[3])}
        if combined != expected:
            raise ArithmeticError(("job pair", a, b, combined))
        pairs += 1
    counts = len(valid), rejects, pairs
    if counts != (126, 7650, 15876):
        raise ArithmeticError("incomplete calendar")
    return counts


if __name__ == "__main__":
    from lagparts import parts
    print("valid, invalid, ordered pairs", check(parts))
