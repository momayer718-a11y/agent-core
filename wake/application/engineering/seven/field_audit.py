"""A second reconstruction of invariant borrowing, complete supports and measured reuse."""

from collections import Counter
from itertools import product

import audit
from audit import same, T
from check_intake import verify as verify_capture
import hold_audit


def predict(history, target, opposite):
    if any(row[0] == target for row in history):
        return audit.known(history, target)
    seen = {}
    for key, wait, offered, _ in history:
        seen.setdefault(key, set()).add(offered-wait)
    hypotheses = set()
    for flip in (1, 2, 4):
        neighbor = target ^ flip
        if neighbor not in seen:
            continue
        toggles = {(a, b) for key in seen for a in seen[key] for b in seen.get(key ^ flip, ())}
        if not toggles or any(i != j for i, j in toggles):
            continue
        for value in seen[neighbor]:
            if any((i != value) == opposite for i, _ in toggles):
                hypotheses.add(value)
    return min(hypotheses) if len(hypotheses) == 1 else None


def other(history, target):
    return predict(history, target, True)


def equal(history, target):
    return predict(history, target, False)


ALL = dict(hold_audit.SECOND, neutral=other, same=equal)


def truth(pair, kind):
    result = []
    for mask in range(8):
        on = [bool(mask & n) for n in (1, 2, 4) if pair & n]
        if kind == "bind":
            result.append(int(not all(on)))
        else:
            result.append(int(on[0] != on[1]))
    return result


def verify_support(summary):
    systems = {(key, style): truth(key, style)
               for key in (3, 5, 6) for style in ("bind", "carry")}
    computed = []
    groups = {}
    for (pair, style), grid in systems.items():
        for included in range(128):
            inputs = [n for n in range(8) if n == 7 or (included >> n) % 2]
            families = [v for v in systems.values() if [grid[n] for n in inputs] == [v[n] for n in inputs]]
            history = [[7, 0, 0, 3], [7, 1, 1, 1], [7, 1, 1, 1], [7, 1, 1, 1]]
            history.extend([n, 1, grid[n]+1, 1] for n in inputs if n != 7)
            for q in range(8):
                options = {v[q] for v in families}
                support = "01" if len(options) == 2 else str(grid[q])
                actions = "".join(str(audit.pick(history, q, fn)) for fn in ALL.values())
                computed.append([pair, style, included, q, grid[q], support, actions])
                for group in (["all"] if q in inputs else ["all", "novel", style]):
                    for label, choice in zip(ALL, actions):
                        key = group, label
                        h = int(choice)
                        event = dict(count=1, possible=grid[q], certain=int(options == {1}),
                                     mixed=int(len(options) > 1), used=1-h, hit=grid[q]*(1-h),
                                     wrong=(1-grid[q])*(1-h), missed=grid[q]*h,
                                     guaranteed=(1-h)*int(options == {1}),
                                     uncertain_use=(1-h)*int(len(options) == 2),
                                     avoidable_miss=h*int(options == {1}))
                        groups.setdefault(key, Counter()).update(event)
    expected = {name: {label: groups[name, label] for label in ALL}
                for name in ("all", "novel", "bind", "carry")}
    same(summary["rows"], computed)
    same(summary["counts"], expected)
    # A change here would refute equivariance. Repeat the actual transformations
    # in the separate evaluation, including all programs and all four decisions.
    T.assertEqual(summary["relabeled"], 6*128*8*48*4)
    T.assertEqual(sorted(summary), ["changes", "counts", "relabeled", "rows"])


def verify_field(samples, raw, result, proof):
    source = verify_capture(samples)
    words = []
    for sample in samples:
        digits = []
        for frames in sample["frames"]:
            n = 0
            for _, r, _ in frames:
                if r == 3:
                    break
                n |= 1 << r
            digits.append(str(n))
        words.append("7777"+"".join(digits))

    def schedules(seq):
        return [[p, mode, c, 15, 2, word] for word in seq for p, mode, c in
                product([3, 5, 6], ["bind", "carry"], [6, 2, 3])]

    unique = schedules(sorted(set(words)))
    same([r["case"] for r in raw], unique)
    lookup = {tuple(key): idx for idx, key in enumerate(unique)}
    cases = schedules(words)
    order = [lookup[tuple(x)] for x in cases]
    T.assertEqual(len(order), 576)
    same(sorted(result), ["index", "measured", "source"])
    same(result["source"], source)
    same(result["index"], order)
    expanded = [raw[n] for n in order]
    audit.verify(cases, expanded, result["measured"], ALL)
    hold_audit.verify_proof(expanded, proof)
