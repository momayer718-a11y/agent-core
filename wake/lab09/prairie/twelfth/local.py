"""Check the prescribed incident views by explicit arithmetic."""
from collections import Counter
from itertools import product
from seam import at, PARTS, RADIX
from tables import table, save_new


def index(fields):
    code = 0
    for v, r in zip(fields, RADIX):
        code = code*r + v % r
    return code


def contract(direction, expected, phase, selector, mark, stamp, ahead, x, live):
    # Derive postconditions via sets rather than a bit-mask procedure.
    reset = phase == 4
    used = {i for i in (0, 1) if phase in (1+i, 3)}
    shift = False
    if mark:
        mismatch = expected != stamp
        if selector == 0 and (mismatch or (not reset and len(used) == 1)):
            shift = True
            turn = direction if mismatch else next(iter(used))
            carry = (1-ahead) if mismatch else (stamp if turn != direction else ahead)
            return shift, stamp, live, (turn, carry, 0, 0)
        reset = mismatch or (not reset and len(used) < 2)
        used.clear()
        expected = stamp = selector // 2
    if reset:
        live = 1
    elif live and x not in used:
        used.add(x)
        live = 0
    mode = 4 if reset else sum([1, 2][i] for i in used)
    return shift, stamp, live, (direction, expected, mode, 0)


def outputs():
    rows = Counter()
    for h in PARTS:
        d, c, p, z = h
        for fields in product(range(2), repeat=5):
            mark, b, ahead, x, live = fields
            moved, b2, live2, out = contract(*h, *fields)
            for s, t, q in product(range(2), range(2), range(60)):
                parts = PARTS[q]
                rear = index(a-u for a, u in zip(h, parts))
                front = 59-q
                expect = index(a-u for a, u in zip(out, PARTS[front]))
                cell = (s, t, b, live, q)
                back = (s, t if mark else 1-t, 1-b, live, rear)
                far = (1-s, t, ahead, 1-live, front)
                new, label = at(back, cell, far, x) if d else at(far, cell, back, x)
                assert new == (1-s, t ^ moved, b2, live2, expect)
                new2, tag = at(far, back, cell, 1-x) if d else at(cell, back, far, 1-x)
                then = list(PARTS[rear])
                then[3] += 1
                assert new2 == (*back[:4], index(then)) and tag == "prepare"
                rows[label] += 1
                rows[tag] += 1
    assert rows["prepare"] == 460800 and sum(rows.values()) == 921600
    for q in range(60):
        center = (0, 0, 0, 0, q)
        for side in (0, 1):
            outer = (side, 1, 1, 1, 59-q)
            new, tag = at(outer, center, outer, side)
            assert new == (1-side, *center[1:])
            rows[tag] += 1
    return {"local.csv": table("event checks", sorted(rows.items()))}


if __name__ == "__main__":
    save_new(outputs())
