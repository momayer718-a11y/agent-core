"""Short independent certificate for the eight-cell, period-three blind spot."""
from itertools import permutations, product


def representatives():
    # Generate labelled devices from the original job descriptions.
    # A swaps 0 and 1. B maps 0 to 2, 2 to 3, and 3 to 0.
    counts = {}
    for left in permutations(range(2, 8)):
        a = (1, 0) + left
        for right in permutations((1, 4, 5, 6, 7)):
            b = (2, right[0], 3, 0) + right[1:]
            order = [0]
            while (i := b[a[order[-1]]]):
                order.append(i)
            if len(order) != 8:
                continue
            key = (order.index(1), order.index(3),
                   tuple(order.index(a[i]) for i in order))
            counts[key] = counts.get(key, 0) + 1
    assert len(counts) == 600 and set(counts.values()) == {24}
    for _, _, a in sorted(counts):
        b = tuple((a.index(i) + 1) % 8 for i in range(8))
        yield a, b


def readout(a, b, word, g, active):
    x = [g] * 8
    moves = ((a, b), (b, a))
    seen = []
    for bit in word:
        x[0] = 1 - g
        if active and x[0] != g:
            x[0] = g
        for destinations in moves[bit]:
            after = [None] * 8
            for i, j in enumerate(destinations):
                after[j] = x[i]
            x = after
        seen.append(x[0])
    return seen


def check():
    # A sufficient subcollection selected after the screen. No minimality claim.
    panel = [553, 534, 272, 228, 417, 236, 156, 188, 328, 352, 275, 443, 435, 305, 262]
    words = set(product((0, 1), repeat=7))
    passed = []
    for a, b in representatives():
        hits = set()
        for w in words:
            obs = readout(a, b, w, 0, False)
            assert readout(a, b, w, 1, False) == [1-v for v in obs]
            for g in (0, 1):
                assert readout(a, b, w, g, True) == [g] * 7
            if 1 in obs:
                hits.add(w)
        passed.append(hits)
    assert len(passed) == 600 and all(passed)
    assert not words.intersection(*passed)
    candidates = words.copy()
    sizes = []
    for j in panel:
        candidates &= passed[j]
        sizes.append(len(candidates))
    assert sizes == [123, 120, 112, 110, 83, 79, 77, 73, 30, 8, 6, 4, 2, 1, 0]
    print("8 cells, individually distinguishable:", len(passed))
    print("universal words remaining on the 15 witnesses:", sizes)


if __name__ == "__main__":
    check()
