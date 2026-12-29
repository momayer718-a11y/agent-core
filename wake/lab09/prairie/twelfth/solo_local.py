"""Semantic comparison using sets and two edge tests, without the update tables."""
from collections import Counter
from itertools import product
from solo import at
from tables import save_new, table

TASKS = tuple(product(range(2), range(2), range(6), range(3)))


def edge_rule(task, entry, exit_edge, w, live, x):
    d, fault, stage, code = task
    removed = (set(), {0}, {1}, {0, 1}, None, None)[stage]
    trouble = bool(entry and (fault or removed == {1-d}))
    if trouble and code in (0, 2):
        return True, True, w, live, ((d+code//2) % 2, 1, 0, 0)
    if entry:
        if trouble:
            stage = 5
        elif removed is None or len(removed) == 2:
            stage = 0
        else:
            stage = 4
        removed = set() if stage == 0 else None
    conflict = 0
    if exit_edge and stage != 5:
        conflict = int(bool(w) != (removed is None))
    if removed is None:
        live = 1
        next_reset = 0
    else:
        if live and x not in removed:
            removed.add(x)
            live = 0
        stage = [set(), {0}, {1}, {0, 1}].index(removed)
        next_reset = int(len(removed) != 2)
    if exit_edge:
        w = next_reset
    return trouble, False, w, live, (d, conflict, stage, 0)


def diff(a, b):
    return ((a[0] ^ b[0])*36 + (a[1] ^ b[1])*18 +
            (a[2]-b[2]) % 6*3 + (a[3]-b[3]) % 3)


def outputs():
    checks = Counter()
    pairs = 0
    for task in TASKS:
        for tests in product((0, 1), repeat=5):
            entry, exit_edge, w, live, x = tests
            enabled, push, target, kept, out = edge_rule(task, *tests)
            for s, t, share in product(range(2), range(2), range(72)):
                others = diff(task, TASKS[share])
                ahead = 71-share
                rear = (s, t ^ (not entry), 0, 0, others)
                cell = (s, t, w, live, share)
                far = (1-s, t ^ (not exit_edge), 1, 1, ahead)
                if task[0]:
                    new, tag = at(rear, cell, far, x)
                    back, kind = at(far, rear, cell, 1-x)
                else:
                    new, tag = at(far, cell, rear, x)
                    back, kind = at(cell, rear, far, 1-x)
                assert new == (1-s, t ^ push, target, kept, diff(out, TASKS[ahead]))
                rear_q = others - others % 3 + (others+enabled) % 3
                assert back == (*rear[:4], rear_q)
                assert kind == ("prepare" if enabled else "idle")
                checks["front", tag] += 1
                checks["rear", kind] += 1
                pairs += 1
    assert pairs == 663552
    for q in range(72):
        for conflict in range(2):
            cell = (0, 1, 0, 1, q)
            neighbor = (1-conflict, 0, 0, 0, 71-q)
            result, tag = at(neighbor, cell, neighbor, 0)
            assert result == (conflict, *cell[1:])
            checks["other", tag] += 1
    return {"solo_local.csv": table("point action cases",
                                    [(*k, v) for k, v in sorted(checks.items())])}


if __name__ == "__main__":
    save_new(outputs())
