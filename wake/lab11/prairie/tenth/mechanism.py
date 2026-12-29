"""Replay the two registered examples, their interventions and the extended family."""
from rotated import Layout
from alternative import Board, plug, OUT
from rail import TARGET


def describe(layout, path, cut):
    def hop(s):
        return str(s // 3) + 'VLR'[s % 3] + ('*' if layout.links[s][0] == cut else '')
    return ' '.join(map(hop, path))


def family(n):
    turns = (2, 0, 0, 2) + (1, 1) * (n - 3)
    row = Layout(n, turns, 0)
    independent = Board(n, (0,) * 6, plug(n, turns))
    bit = row.masks[3]
    closed = 2 * n + 1
    init = (1 << (2 * n)) - 1
    warm = ['0R', '2R', '4V', '5R']
    for j in range(3, n):
        warm += [str(2 * j + 1) + 'V']
        warm += [str(2 * k) + 'L' for k in range(j, 2, -1)]
        warm += ['4V']
        warm += [str(2 * k + 1) + 'R' for k in range(2, j + 1)]
    warm += ['1V']
    prefix = ['0L'] + [str(2 * i) + 'L' for i in range(n - 1, 2, -1)]
    suffix = [str(2 * i + 1) + 'R' for i in range(2, n)] + ['1V']
    normal = prefix + ['4V'] + suffix
    first = prefix + ['4V*', '4L', '2V', '3R'] + suffix
    short = prefix + ['4V*', '4L', '2V', '3L', '1V']

    def check(x, cut, expected, after, freeze=0):
        dest, end, route, mask = row.run(x, cut, freeze)
        assert dest == TARGET and end == after
        assert describe(row, route, cut).split() == expected
        result, y, visits, edges = independent.trip(x, cut, freeze)
        assert result == OUT and y == end and mask == edges
        assert [s // 3 for s in route] == [v // 3 for v in visits]

    check(init, -3, warm, bit)
    check(bit, -3, normal, bit)
    check(0, -3, normal, 0)
    check(bit, closed, first, 0)
    check(0, closed, short, 0)
    check(bit, closed, first, bit, bit)
    # Stop just after the choice at 3. Every visit clears its bit.
    path = row.run(bit, closed)[2]
    last_write = next(i for i, s in enumerate(path) if s // 3 == 3)
    cropped = bit & ~row.coverage(path[:last_write + 1])
    assert cropped == 0 and 1 not in [s // 3 for s in path[:last_write + 1]]
    assert bit & ~row.coverage(path[:last_write]) == bit
    assert len(warm) == (n - 1)**2 + 1
    assert (len(normal), len(first), len(short)) == (2*n - 2, 2*n + 1, n + 3)
    print('family', n, len(warm), len(normal), len(first), len(short), int(len(short) <= len(normal)))
    if n == 5:
        for name, seq in [('warm', warm), ('ordinary', normal), ('first', first), ('next', short)]:
            print('path', name, *seq)
        for name, state in [('no_cut', bit), ('experienced', 0), ('inhibit_3', bit),
                            ('transplant_3', bit ^ bit), ('crop_after_3', cropped)]:
            # The common intervening ordinary slot.
            before = row.run(state)[1]
            assert before == state
            outcome, end, trace, _ = row.run(before, closed)
            assert outcome == TARGET
            print('arm', name, before, len(trace), end)


def flip_case():
    row = Layout(4, (2, 0, 0, 2, 1, 1), 42)
    x, cut, p = 255, 5, 4
    assert row.steady(x) == (x, 0, p)
    q = x
    for _ in range(p):
        dest, a, route, _ = row.run(q)
        print('normal', q, a, len(route), describe(row, route, -3))
        q = a
    d1, after, first, _ = row.run(x, cut)
    y = row.wait(after, p)
    d2, b, second, _ = row.run(y, cut)
    assert d1 == d2 == TARGET and after == b and row.wait(b, p) == y
    assert row.same(x, y) and row.same(after, row.run(x)[1])
    assert (len(first), len(second)) == (15, 10)
    print('flip', x, after, len(first), describe(row, first, cut))
    print('flip', y, b, len(second), describe(row, second, cut))
    for i, mask in enumerate(row.masks):
        if (x ^ y) & mask:
            for label, start in [('put', x ^ mask), ('undo', y ^ mask)]:
                assert row.same(x, start)
                dest, end, route, _ = row.run(start, cut)
                print('bit', i, label, start, dest, len(route), int(route == second),
                      int(route == first), int(dest == TARGET and row.same(end, row.run(x)[1])))


def main():
    for n in range(3, 65):
        family(n)
    flip_case()


if __name__ == '__main__':
    main()
