"""Independent check using neighborhood sizes and the first loss of feasibility."""

from csv import DictReader
from itertools import combinations, permutations
from math import factorial
from pathlib import Path


def rows(name):
    with Path(name).open(encoding="ascii", newline="") as f:
        yield from DictReader(f)


def feasible(mask):
    # For every subset of stalls, count distinct possible suppliers.
    neighbors = [{j for j in range(3) if mask & (1 << (3*i+j))} for i in range(3)]
    return all(len(set.union(*part)) >= count
               for count in range(1, 4) for part in combinations(neighbors, count))


def check():
    yes = [feasible(m) for m in range(512)]
    fact = [factorial(i) for i in range(10)]
    losses = []
    true = [0]*10
    all_calls = [0]*10
    renewals = [0]*10
    for m in range(512):
        if not yes[m]:
            continue
        n = m.bit_count()
        true[9-n] += fact[9-n]*fact[n]
        all_calls[10-n] += fact[9-n]*fact[n]
        renewals[10-n] += 3*fact[9-n]*fact[n-1]
        for i in range(9):
            bit = 1 << i
            if m & bit and not yes[m-bit]:
                losses.append((bit, m-bit, 10-n))
    assert sum(fact[d-1]*fact[9-d] for _, _, d in losses) == fact[9]

    expected = {}
    for w in range(512):
        # By symmetry each live edge has the same aggregate chance of
        # being next in prefixes where the market is still feasible.
        calls = [n*w.bit_count()//9 for n in all_calls]
        missed = [0]*10
        wrong = [0]*10
        for bit, rest, d in losses:
            if bit & w:
                continue
            size = 9-d
            rescue = (rest & w).bit_count()
            free = size-rescue
            missed[d] += fact[d-1]*fact[size]
            # Count continuing errors by prefixes that miss every watched
            # edge. The first later hit, if any, consumes just one recheck.
            for t in range(free+1):
                prefixes = fact[d-1]*fact[free]//fact[free-t]
                wrong[d+t] += prefixes*fact[size-t]
                if rescue:
                    calls[d+t+1] += prefixes*rescue*fact[size-t-1]
        assert sum(missed)*9 == fact[9]*(9-w.bit_count())
        assert (wrong[9] == 0) == (not yes[511-w])
        expected["fixed", w] = (missed, wrong, calls)
    for mode, w in (("first", 273), ("last", 84), ("least_overlap", 273)):
        expected[mode, w] = ([0]*10, [0]*10, renewals)

    for row in rows("days.csv"):
        missed, wrong, calls = expected[row["policy"], int(row["watch"])]
        d = int(row["day"])
        assert list(map(int, list(row.values())[3:])) == [true[d], missed[d], wrong[d], calls[d]]
    for row in rows("withdrawal.csv"):
        w = int(row["watch"])
        missed, wrong, calls = expected.pop((row["policy"], w))
        assert list(map(int, list(row.values())[2:])) == [
            w.bit_count(), fact[9], sum(missed), wrong[9], sum(wrong), sum(calls)]
    assert not expected

    # In addition to the count, test the earliest examples by visiting
    # complete orders directly. Their first failing moment can be found
    # before simulating any scheduling decisions.
    first = {}
    last = {}
    for order in permutations(range(9)):
        m = 511
        for tick, edge in enumerate(order, 1):
            m -= 1 << edge
            if not yes[m]:
                break
        for w in (7, 273):
            if (1 << edge) & w:
                continue
            if w not in first or tick < first[w][0]:
                first[w] = tick, order
            if not w & m and w not in last:
                last[w] = order
    assert set(first) == {7, 273} and set(last) == {273}
    for row in rows("withdrawal_examples.csv"):
        w, tick = int(row["start"]), int(row["day"])
        order = first[w][1] if row["case"] == "earliest" else last[w]
        edge = order[tick-1]
        assert row["removed"] == f"r{edge//3}{edge%3}"
        remaining = sum(1 << i for i in order[tick:])
        assert int(row["live"]) == remaining
        assert int(row["truth"]) == yes[remaining]
        if row["policy"] == "fixed":
            last_hit = max([d for d in range(1, tick+1) if w & (1 << order[d-1])], default=0)
            assert int(row["sign"]) == yes[sum(1 << i for i in order[last_hit:])]
        else:
            assert row["truth"] == row["sign"]
    print("Withdrawal totals and earliest examples verified independently.")
