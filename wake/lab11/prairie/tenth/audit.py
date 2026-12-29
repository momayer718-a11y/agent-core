"""Compare complete rows and interventions using socket wiring and the visibility test."""
from collections import Counter
from itertools import product
from pathlib import Path
from alternative import Board, OUT, HOME, classify, judge, plug, repeated

ROOT = Path(__file__).resolve().parent


def data(name):
    return [line.split() for line in (ROOT / (name + '.txt')).read_text().splitlines()]


def common(board, x, counters):
    screen = board.screen(x)
    edges = board.free(x)[3]
    counters['unused'] += len(board.ends) - edges.bit_count()
    for cut in range(len(board.ends)):
        if not edges & (1 << cut):
            continue
        verdict = classify(board, x, cut, screen)
        if isinstance(verdict, str):
            counters[verdict] += 1
            counters['delayed'] += verdict in ('visible', 'no_new')
            continue
        counters['delayed'] += 1
        counters['hidden'] += 1
        counters['different'] += int(verdict[0] != x)
        counters[verdict[3]] += 1
        if verdict[3] == 'faster':
            punctual = len(verdict[5]) <= len(board.free(x)[2])
            counters['on_time'] += punctual
            counters['clean_fast'] += verdict[-1]
            counters['clean_time'] += punctual and verdict[-1]
        yield cut, screen, verdict


def straight():
    initial = data('rail')
    follow = data('repeat')
    cols = initial[0][2:]
    table = {tuple(r[:2]): list(map(int, r[2:])) for r in initial if r[0].isdigit()}
    fates = {tuple(r[:-1]): int(r[-1]) for r in follow if r[0] in ('D', 'F') and r[1] != 'second' and r[1] != 'n'}
    transfers = {(r[2], r[3], r[4]): r[3:] for r in follow if r[0] == 'A' and r[1] == '6'}
    totals = Counter()
    for n in range(3, 7):
        socket = plug(n, (0,) * (2 * n - 2))
        for chart in product(range(2), repeat=6):
            rule = ''.join(map(str, chart))
            board = Board(n, chart, socket)
            valid = board.cycles()
            c = Counter(layouts=board.size, cyclic=len(valid), all=len(valid)*len(board.ends))
            for x in valid:
                for cut, screen, verdict in common(board, x, c):
                    kind = verdict[3]
                    fate, mu, lengths = repeated(board, x, cut, screen)
                    fates['F', str(n), rule, kind, fate] -= 1
                    fates['D', kind, fate, str(len(lengths)), str(mu)] -= 1
                    if kind == 'faster':
                        result = list(map(str, judge(board, x, cut, screen, *verdict)))
                        assert transfers.pop((rule, str(x), str(cut))) == result, (n, rule, x, cut)
            assert table.pop((str(n), rule)) == [c[key] for key in cols], (n, rule)
            totals.update(c)
    assert not any(fates.values()) and not table and not transfers
    print('straight', *(totals[k] for k in cols), flush=True)


if __name__ == '__main__':
    straight()


def rotated():
    lines = data('rotated')
    header = lines[0][3:]
    table = {tuple(r[:3]): list(map(int, r[3:])) for r in lines if r[0].isdigit()}
    for n in range(3, 6):
        total = Counter()
        counter = {}
        for turns in product(range(3), repeat=2 * n - 2):
            socket = plug(n, turns)
            for chart in product(range(2), repeat=6):
                board = Board(n, chart, socket)
                for bit in (0, 1):
                    c = counter.setdefault((chart, bit), Counter())
                    c['start'] += 1
                    x, warm = board.settle(bit * (board.size - 1))
                    if warm is None:
                        c['bad_return' if x == HOME else 'bad_loop'] += 1
                        continue
                    c['ready'] += 1
                    c['uniform'] += warm == 0
                    c['cuts'] += len(board.ends)
                    normal = board.free(x)[2]
                    for cut, screen, verdict in common(board, x, c):
                        y, a, first, kind, b, second, clean = verdict
                        if kind != 'faster':
                            continue
                        p, z, exposed, keep = screen
                        end, mu, lengths = repeated(board, x, cut, screen)
                        # The initial velocity must never recur. A return to
                        # the first state is a counterexample even for a 1-cycle.
                        if end != 'cycle' or not mu or max(lengths[1:]) >= len(first):
                            continue
                        c['lasting'] += 1
                        punctual = max(lengths[1:]) <= len(normal)
                        c['punctual'] += punctual
                        c['raw_lasting'] += warm == 0
                        c['raw_time'] += warm == 0 and punctual
                        change = x ^ y
                        avoid = board.seen(normal) | board.seen(board.ends[cut])
                        if change & avoid or change & ~board.seen(first):
                            continue
                        out, v, trace, _ = board.trip(x, cut, change)
                        if out != OUT or trace != first or (v ^ z) & (exposed | keep):
                            continue
                        c['remote'] += 1
                        c['remote_time'] += punctual
                        c['raw_remote'] += warm == 0
                        c['raw_both'] += warm == 0 and punctual
        for (chart, bit), c in counter.items():
            c['fast'] = c.pop('faster', 0)
            c['slow'] = c.pop('slower', 0)
            key = (str(n), ''.join(map(str, chart)), str(bit))
            assert table.pop(key) == [c[k] for k in header], key
            total.update(c)
        print('rotated', n, *(total[k] for k in header), flush=True)
    assert not table
