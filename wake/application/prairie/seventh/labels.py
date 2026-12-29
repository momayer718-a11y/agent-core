"""Run the start-label and constructive checks in LABELS.md."""
from collections import Counter
import json
from pathlib import Path
from bridge import high_base, augment
from machine import compile_table, replay
from stream import Planner


def jobs():
    seen = set()
    with Path(__file__).with_name('skew.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            old = json.loads(line)
            pair = tuple(old['x']), tuple(old['y'])
            if pair not in seen:
                seen.add(pair)
                yield 'old', *pair, old
    for d in [*range(4, 19), 23, 31]:
        yield 'long', (2, 2, d-1), (d,), None


def control(values, cutoffs):
    blocks, i = [], 0
    while i < len(values):
        start = i
        last = cutoffs[values[i]]
        while i < len(values) and values[i] <= last:
            i += 1
        blocks.append(values[start:i])
    return blocks


def compare(planner, values):
    best = planner.blocks(values)
    cautious = control(values, planner.H)
    loose = control(values, planner.E)
    bad = any(b[-1] > planner.H[b[0]] and b[0]+1 in b for b in loose)
    return len(best), len(cautious), len(loose), int(bad)


def test_one(kind, x, y, old, allowance):
    planner = Planner(x, y, limit=allowance)
    values = planner.feasible
    capacity = planner.m+planner.n+1
    row = dict(kind=kind, x=x, y=y, states=planner.states, half=0,
               base=high_base(x, y), low=None, runs=[], jumps=[], blocks=[], subsets=[])
    if old is not None:
        for key in ('H', 'E'):
            assert getattr(planner, key) == {i:h for i,h in enumerate(old[key]) if h is not None}, (x,y,key)
    else:
        for start in (6, 7):
            assert planner.E[start] == capacity-1 and planner.H[start] == capacity-2, (x,y,start)
    for test in ((), values+(capacity,), (0,)):
        try:
            planner.catalog(test)
        except ValueError:
            pass
        else:
            raise AssertionError(("invalid whitelist", x, y, test))
    if not values:
        assert row['base'] is None
        return row
    assert row['base'] is not None
    left, last = values[0], values[-1]
    assert values == tuple(range(left, last+1))

    def execute(plans, table=None):
        if table is None:
            table = compile_table(x, y, plans)
        for p, word in plans.items():
            assert replay(x, y, capacity, p, table) == word
            row['half'] += 2*len(word)

    row['low'] = planner.plans([left])[left]
    start = row['base'].count('T')
    assert left <= start <= last
    for p in values:
        base = row['base'] if p >= start else row['low']
        execute({p:augment(x, y, base, p)})
    for p in values:
        h, e = planner.H[p], planner.E[p]
        family = planner.plans(range(p, h+1))
        execute(family)
        row['runs'].append(family[h])
        if e > h:
            assert e == h+1
            jump = planner.plans([p, *range(p+2, e+1)])
            execute(jump)
            row['jumps'].append([p, jump[p], jump[e]])
            try:
                planner.plans((p, p+1, e))
            except ValueError:
                pass
            else:
                raise AssertionError(("admitted a forbidden triple", x,y,p))
    for block, table in planner.catalog(values):
        execute(planner.plans(block), table)
        row['blocks'].append(block)
    row['whole'] = compare(planner, values)
    if kind == 'old' and len(values) <= 13:
        histogram = Counter()
        for mask in range(1, 1 << len(values)):
            allowed = tuple(p for j, p in enumerate(values) if mask & (1 << j))
            histogram[compare(planner, allowed)] += 1
        row['subsets'] = [list(key)+[count] for key, count in sorted(histogram.items())]
        row['states'] += sum(histogram.values())
    return row


def run():
    states = steps = 0
    for entry in jobs():
        row = test_one(*entry, 50_000_000-states)
        states += row['states']
        steps += row['half']
        assert states <= 50_000_000 and steps <= 20_000_000
        print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
