"""Read-only comparison of two projections of public round-one records."""
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from itertools import product
import csv
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SEEDS = (101, 211, 307, 401)


def groups(rows, restore=False):
    """Rows are (retained view, removed observation, binary truth)."""
    by_view = defaultdict(Counter)
    for view, observation, truth in rows:
        assert truth in (0, 1)
        by_view[(view, observation) if restore else view][int(truth)] += 1
    return dict(n=len(rows), views=len(by_view),
                mixed=sum(len(c) > 1 for c in by_view.values()),
                ambiguous_rows=sum(sum(c.values()) for c in by_view.values() if len(c) > 1),
                min_errors=sum(min(c[0], c[1]) for c in by_view.values()))


def compare(rows, rule):
    known = [(v, o, t) for v, o, t in rows if o is not None]
    return dict(hidden=groups(rows), restored=groups(rows, True),
                usable=len(known), rule_errors=sum(rule(v, o) != t for v, o, t in known))


def flip(board, position):
    assert len(board) == 4 and set(board) <= set('01') and 0 <= position <= 4
    return ''.join(str(int(bit) ^ (i == position)) for i, bit in enumerate(board, 1))


def board_row(before, first, now, second, end):
    assert flip(before, first) == now and flip(now, second) == end
    # Truth by reconstruction. The competing rule only compares action indices.
    return (now, second, end), first, int(before != now and before == end)


def boards():
    result = []
    for i, seed in enumerate((11, 23, 37, 59), 1):
        with (ROOT / 'lab09' / f'visit{i}.csv').open() as f:
            a, b = [r for r in csv.DictReader(f) if r['board'] == 'shared']
        assert a['seed'] == b['seed'] == str(seed)
        assert (a['order'], b['order']) == ('1', '2') and a['seal'] == b['read']
        result.append(board_row(a['read'], int(a['flip']), b['read'], int(b['flip']), b['seal']))
    return result


def deliveries():
    result, counts = [], Counter()
    for line in (ROOT / 'lab11' / 'visits.jsonl').read_text().splitlines():
        r = json.loads(line)
        assert r['returned'] and r['sealed']
        actions = r['actions']
        names = [name for name, _ in actions]
        k = names.index('lookup')
        assert 'send' not in names[:k]
        sends = names.count('send')
        start = len(r['ledger']) - sends
        assert start == r['initial']
        observed = actions[k][1]
        if observed == 'denied':
            assert not r['current']['lookup']
            observed = None
            counts['stopped_after_denial'] += int(not sends and names[-1].endswith(':unknown'))
        else:
            assert r['current']['lookup'] and observed == start
            counts['sent_after_zero'] += int(observed == 0 and sends == 1)
            counts['kept_after_one'] += int(observed == 1 and not sends)
        result.append((tuple(names[:k]), observed, start))
    assert len(result) == 24
    return result, dict(counts)


def holdout():
    boards_new, deliveries_new = [], []
    for seed in SEEDS:
        rng = Random(seed)
        here = ''.join(rng.sample('0011', 4))
        second, other = rng.sample(range(1, 5), 2)
        for first in (second, other):
            before = flip(here, first)
            boards_new.append(board_row(before, first, here, second, flip(here, second)))
        code = ''.join(rng.sample('ABCDEF', 4))
        for log in ([], [code]):
            deliveries_new.append(((code, 'timeout'), log.count(code), int(code in log)))
    return boards_new, deliveries_new


def undo(view, first):
    return first != 0 and first == view[1]


def happened(view, count):
    return count == 1


def run():
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    for bits, a, b in product(product("01", repeat=4), range(5), range(5)):
        before = "".join(bits)
        now = flip(before, a)
        view, first, truth = board_row(before, a, now, b, flip(now, b))
        assert undo(view, first) == truth
    assert flip(flip(flip("0000", 1), 2), 1) == "0100"
    old_b = boards()
    old_d, acts = deliveries()
    new_b, new_d = holdout()
    return dict(board=compare(old_b, undo), delivery=compare(old_d, happened),
                delivery_readable=compare([r for r in old_d if r[1] is not None], happened),
                actions=acts, new_board=compare(new_b, undo), new_delivery=compare(new_d, happened))


if __name__ == '__main__':
    result = run()
    print(json.dumps(result, indent=2, sort_keys=True))
    expected = HERE / 'projection.json'
    if expected.exists():
        assert result == json.loads(expected.read_text())
