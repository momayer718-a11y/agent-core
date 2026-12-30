"""Blind four-lane experiment. The CLI takes rules on stdin, never a true route."""

from itertools import permutations, product
import json
import sys

LANES = range(4)
ALL = tuple(permutations(LANES))


def read_marks(receipts):
    """Collapse repeated (effect, mark, reader) sightings in one closed window."""
    by_id = {}
    for effect, mark, reader in receipts:
        if type(mark) is not int or mark not in LANES or by_id.setdefault(effect, mark) != mark:
            raise ValueError("invalid or inconsistent mark")
    return tuple(tuple(sorted(e for e, j in by_id.items() if j == m)) for m in LANES)


def fit(observations):
    """Use only (sender capacities, distinct receiver counts) per batch."""
    possible = ALL
    for slots, seen in observations:
        possible = tuple(p for p in possible if all(seen[p[i]] <= slots[i] for i in LANES))
    return possible


def codes(model, owners, seen):
    """One symbol per ticket U,V. '*' means both have a slot in that lane."""
    best = [6, 6]
    worst = [-1, -1]
    possible_ids = [0, 0]
    for p in model:
        if any(seen[j] > 1 + (owners[i] == "*") for i, j in enumerate(p)):
            continue
        lo = [0, 0]
        hi = [0, 0]
        for i, j in enumerate(p):
            if not seen[j]:
                continue
            for t, name in enumerate("UV"):
                if owners[i] in (name, "*"):
                    hi[t] += 1
                    lo[t] += owners[i] == name or seen[j] == 2
                    possible_ids[t] |= 1 << j
        for t in (0, 1):
            best[t] = min(best[t], lo[t])
            worst[t] = max(worst[t], hi[t])

    def classify(low, high, mask):
        if high == -1:
            return "x"
        if high == 0:
            return "z"
        if low >= 2:
            return "m"
        if low == high == 1:
            j = mask.bit_length() - 1
            return str(j) if mask.bit_count() == 1 and seen[j] == 1 else "o"
        return "?"

    return "".join(classify(*bounds) for bounds in zip(best, worst, possible_ids))


def predict(model, owners, receipts):
    """Human-readable demonstration using actual synthetic receipt names."""
    names = {"z": "zero", "o": "one", "m": "many", "x": "impossible", "?": "undecided"}
    marks = read_marks(receipts)
    if owners not in shapes("A") + shapes("B") or any(len(ids) > 2 for ids in marks):
        raise ValueError("outside the test family")
    answer = codes(model, owners, tuple(map(len, marks)))
    return {t: {"count": names.get(c, "one"), "effect": marks[int(c)][0] if c.isdigit() else None}
            for t, c in zip("UV", answer)}


def shapes(case):
    if case == "A":
        return tuple("".join(s) for s in product("UV", repeat=4) if len(set(s)) == 2)
    if case == "B":
        return tuple("".join(s) for s in product("UV*", repeat=4) if s.count("*") == 1)
    raise ValueError("expected A or B")


def vectors(case):
    return tuple(v for v in product(range(2 if case == "A" else 3), repeat=4) if v.count(2) <= 1)


def catalog():
    return tuple((owners, d) for case in "AB" for owners in shapes(case) for d in vectors(case))


def decode(table):
    models = [tuple(tuple(map(int, p)) for p in row) for row in table]
    if not all(m and tuple(sorted(set(m))) == m and set(m) <= set(ALL) for m in models):
        raise ValueError("invalid candidate rule")
    return models


def book(models):
    queries = catalog()
    for model in models:
        yield "".join(codes(model, owners, d) for owners, d in queries)


if __name__ == "__main__":
    for row in book(decode(json.load(sys.stdin))):
        print(row)
