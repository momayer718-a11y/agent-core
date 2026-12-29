"""A repeated quiet projected state is a certificate, even if raw shares differ."""
from itertools import product
from random import Random
from solo import at, equal_edges, read, paint
from tables import table, save_new

SIZES = (5, 9, 15, 17, 21, 33)
COLS = ("n group run input first_H cut choices idle prepares pairs moves solo wrong "
        "repairs solo_repairs period start_cycle end_H end_M at_edge")


def initial(n, a, r):
    random = Random(71000000+100000*n+100*a+r)
    x = (0,)*(n//2)+(1,)*(n-n//2)
    if a == 0:
        return x, [(0,)*5]*n
    if a == 2:
        return x, [(c, c, 0, 0, 0) for c in paint(n, {0})]
    if a == 1:
        x = tuple(i % 2 for i in range(n))
    if a == 3:
        x = tuple(random.randrange(2) for _ in range(n))
    cells = []
    for _ in range(n):
        w, code = divmod(random.randrange(1152), 72)
        cells.append((w >> 3, (w >> 2) & 1, (w >> 1) & 1, w & 1, code))
    return x, cells


def bits(values):
    return sum(1 << i for i in values)


def site_bits(cells, k):
    return bits(i for i, c in enumerate(cells) if c[k])


def sample(n, a, r):
    x, cells = initial(n, a, r)
    clock = Random(92000000 + 100000*n + 100*a + r)
    correct = int(2*sum(x) > n)
    h, m = [bits(equal_edges(cells, k)) for k in (0, 1)]
    w, live = site_bits(cells, 2), site_bits(cells, 3)
    seen = {}
    idle = preparations = collisions = moves = solo = wrong = repairs = solo_repairs = 0
    first_h = period = start_cycle = None
    cap = 120*n*n
    edge = None
    for t in range(cap+1):
        one = h.bit_count() == 1
        if one:
            if first_h is None:
                first_h = t
            edge = h.bit_length()-1
            task = read(cells, edge)
            d = task[0]
            front, rear = (edge+d) % n, (edge+1-d) % n
            rear_out, tag = at(cells[rear-1], cells[rear], cells[(rear+1) % n], x[rear])
            assert tag in ("idle", "prepare")
            if rear_out == cells[rear]:
                key = edge, task, m, w, live
                old = seen.get(key)
                if old is not None and old[0] != solo:
                    period = solo-old[0]
                    assert period > 0 and period % n == 0 and old[1] == wrong
                    start_cycle = old[2]
                    break
                if old is None:
                    seen[key] = solo, wrong, t
            else:
                seen.clear()
        if t == cap:
            break
        if one:
            j = (min(front, rear), max(front, rear))[clock.randrange(2)]
        else:
            touching = h | (h >> (n-1)) | ((h << 1) & ((1 << n)-1))
            rank = clock.randrange(touching.bit_count())
            for _ in range(rank):
                touching &= touching-1
            j = (touching & -touching).bit_length()-1
        old = cells[j]
        cell, tag = at(cells[j-1], old, cells[(j+1) % n], x[j])
        if tag == "idle":
            assert cell == old
            idle += 1
            continue
        if tag == "prepare":
            preparations += 1
        else:
            assert old[0] != cell[0]
            if tag == "pair":
                collisions += 1
                assert not one
            else:
                moves += 1
                repair = tag in ("push", "reverse", "restart")
                repairs += repair
                if one:
                    assert front == j
                    solo += 1
                    wrong += (correct != d)
                    solo_repairs += repair
            adj = (1 << j) | (1 << ((j-1) % n))
            h ^= adj
            if cell[1] != old[1]:
                m ^= adj
            if cell[2] != old[2]:
                w ^= 1 << j
            if cell[3] != old[3]:
                live ^= 1 << j
        cells[j] = cell
    assert t == idle + preparations + collisions + moves
    assert (h, m) == tuple(bits(equal_edges(cells, k)) for k in (0, 1))
    assert (w, live) == (site_bits(cells, 2), site_bits(cells, 3))
    return (n, a, r, "".join(map(str, x)), first_h, int(period is None), t,
            idle, preparations, collisions, moves, solo, wrong, repairs, solo_repairs,
            period, start_cycle, h.bit_count(), m.bit_count(), edge)


def outputs():
    data, summary = [], []
    for n, a in product(SIZES, range(4)):
        block = [sample(n, a, r) for r in range(16)]
        data.extend(block)
        d = [dict(zip(COLS.split(), row)) for row in block]
        ended = [z for z in d if z["cut"] == 0]
        summary.append((n, a, len(block), len(ended), len(block)-len(ended),
                        sum(z["end_M"] > 1 for z in ended), sum(z["wrong"] > 0 for z in d),
                        sum(z["choices"] for z in d), max(z["choices"] for z in d)))
    return {
        "solo_sample.csv": table(COLS, data),
        "solo_summary.csv": table("n group trials certified cut multi ever_wrong choices max_seen",
                                  summary),
    }


if __name__ == "__main__":
    save_new(outputs())
