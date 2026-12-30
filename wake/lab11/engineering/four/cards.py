"""Receiver-table search. The sender has one symbol, selected before seeing the public side."""

from itertools import combinations, product
import json


def separates(left, right):
    relation = set(zip(left, right, strict=True))
    return ("A", "B") in relation and ("B", "A") in relation


def maximum(symbols, reserve):
    # Fill extra blanks arbitrarily, keeping one per row if sync matters.
    # This cannot destroy an existing pair of opposing responses.
    words = [row for row in product("AB?", repeat=symbols) if row.count("?") == reserve]
    compatible = []
    for i, row in enumerate(words):
        compatible.append(sum(1 << j for j, other in enumerate(words[:i]) if separates(row, other)))
    best = []

    def visit(pending, active):
        if len(active) > len(best):
            best[:] = active
        while pending and len(active) + pending.bit_count() > len(best):
            last = pending.bit_length()-1
            pending ^= 1 << last
            visit(pending & compatible[last], active + [last])

    visit((1 << len(words))-1, [])
    return {"rows": len(words), "max": len(best), "example": ["".join(words[j]) for j in best]}


def check_schedules(n):
    slots = [set(row) for row in combinations(range(n), n//2)]
    same = full = reduced = omitted = 0
    for a, b in product(slots, repeat=2):
        if a == b:
            same += 1
            continue
        i = min(a-b)
        if i not in a or i in b:
            raise AssertionError("index witness")
        full += 1
        if n == 4:
            opposite = a.isdisjoint(b)
            group_a = min(tuple(sorted(a)), tuple(sorted(set(range(n))-a)))
            group_b = min(tuple(sorted(b)), tuple(sorted(set(range(n))-b)))
            if (group_a == group_b) != opposite:
                raise AssertionError("fold")
            reduced += int(not opposite)
            omitted += int(opposite)
    return dict(schedules=len(slots), equal=same, all_different=full,
                folded_answered=reduced, folded_skipped=omitted)


def run():
    return {"sync_allowed": {str(k): maximum(k, 1) for k in range(1, 6)},
            "sync_excluded": {str(k): maximum(k, 0) for k in range(1, 6)},
            "examples": {str(n): check_schedules(n) for n in (3, 4)}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
