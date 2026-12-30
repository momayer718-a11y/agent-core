"""Independent prediction, action equivalence, and comparisons for the held-out cases."""

from itertools import product, permutations

import audit
from audit import T, same


def held():
    patterns = ["AHBHCHXHYHZH", "BHAHXHCHXHBH", "ABCXYZHABXHH", "AHBHCHHHHHHA"]
    words = [audit.order(s, p) for s in patterns for p in permutations(range(3))]
    words.append("7777777777777777")
    T.assertEqual(len(set(words)), 25)
    return [[w, kind, slot, 14, 3, x] for x in words for w in (3, 5, 6)
            for kind in ("bind", "carry") for slot in (6, 2, 3)]


def estimated(history, word):
    if not history:
        return None
    values = {(format(row[0], "03b"), row[2]-row[1]) for row in history}
    target = format(word, "03b")
    if any(x == target for x, _ in values):
        return audit.known(history, word)
    arrows = [set() for _ in range(3)]
    for (x, a), (y, b) in product(values, repeat=2):
        if a < b:
            diffs = [j for j in range(3) if x[j] != y[j]]
            if len(diffs) == 1:
                j = diffs[0]
                arrows[j].add((x[j], y[j]))

    def begins(x, y):
        return all(u == v or directions == {(u, v)} for u, v, directions in zip(x, y, arrows))

    feasible = {0, 1}
    for x, val in values:
        if begins(x, target):
            feasible = {v for v in feasible if v >= val}
        if begins(target, x):
            feasible = {v for v in feasible if v <= val}
    feasible.intersection_update({v for _, v in values})
    return feasible.pop() if len(feasible) == 1 else None


SECOND = dict(exact=audit.known, direction=estimated)


def verify_proof(data, result):
    # Group using the actual all-direct local records including returns.
    pools = {"own": {}, "safe": {}, "new_own": {}, "new_safe": {}}
    pairs, triples = [], []
    for i, row in enumerate(data):
        pair, style, slot, _, _, word = row["case"]
        bare, paid = [row["arms"][key][0] for key in ("bare", "paid")]
        if slot == 6:
            trio = data[i:i+3]
            same([one["case"][2] for one in trio], [6, 2, 3])
            T.assertEqual(len({tuple(one["case"][:2]+one["case"][3:]) for one in trio}), 1)
            for how in ("bare", "paid"):
                T.assertEqual(len({one["arms"][how][1] for one in trio}), 1)
            triples.append([i, i+1, i+2])
        if style == "bind":
            twin = data[i+3]
            end = min((p for p in range(16) if (int(word[p]) & pair) == 0), default=None)
            for label, history in (("bare", bare), ("paid", paid)):
                other = twin["arms"][label][0]
                same([a[:4] for a in history[:end]], [b[:4] for b in other[:end]])
                if end is not None:
                    T.assertEqual(history[end][0], other[end][0])
                    T.assertLess(history[end][2]-history[end][1], 2)
                    T.assertEqual(history[end][2]-other[end][2], 1)
            pairs.append([i, i+3, end])
        for k in range(4, 16):
            history = tuple(tuple(event[:4]) for event in bare[:k])
            identity = (history, bare[k][0])
            d = int(bare[k][2] > 0)
            T.assertEqual(int(paid[k][4] > bare[k][4]), d)
            for kind, bit in [("own", d), ("safe", d if slot != 2 else 0)]:
                pools[kind].setdefault(identity, []).append([i, k, bit])
                if word[k] not in word[:k]:
                    pools["new_"+kind].setdefault(identity, []).append([i, k, bit])

    answer = {}
    for label, bank in pools.items():
        entries = []
        for group in bank.values():
            n = sum(x[2] for x in group)
            positions = [min((x[:2] for x in group if x[2] == b), default=None) for b in (1, 0)]
            entries.append([group[0][:2], len(group), n, *positions])
        mixed = [r for r in entries if r[3] and r[4]]
        answer[label] = dict(rows=entries, count=sum(r[1] for r in entries), groups=len(entries),
                             possible=sum(r[2] for r in entries), mixed=len(mixed),
                             covered=sum(r[1] for r in mixed),
                             least=sum(min(r[1]-r[2], r[2]) for r in mixed),
                             certain=sum(r[1] for r in entries if r[4] is None))
    same(result, dict(groups=answer, pairs=pairs, triples=triples))


def verify(data, stats, proof):
    T.assertEqual(len(data), 450)
    audit.verify(held(), data, stats, SECOND)
    verify_proof(data, proof)
