"""Run the two signal interfaces, and the label versus check frontier."""
from collections import Counter
import json
from pathlib import Path
from capped import Choice, program, catalog, minimum_checks, _ordered, _partition
from machine import replay
from stream import Planner


class TestHost:
    """The instrumentation belongs to the checker, never to the controller."""
    def __init__(self, ops):
        self.ops = ops
        self.calls = []

    def __getitem__(self, key):
        op = self.ops[key[:-1]]
        if not isinstance(op, Choice):
            return op
        assert key[0] == -1 and key[-1] in (0, 1)
        if op.mode == 'gate':
            assert op.on[:2] == ('pick', 2)
            assert op.off is None or op.off[:2] in (('pick', 0), ('pick', 1))
        self.calls.append(key[3])
        return op.on if key[-1] else op.off


def inspect(planner, plans, mode, row, provided=None):
    ops = provided if provided is not None else program(planner.x, planner.y, plans, mode)
    forks = [key for key, v in ops.items() if isinstance(v, Choice)]
    totals = sorted(plans)
    assert sorted(k[3] for k in forks) == totals[:-1]
    assert all(k[0] == -1 for k in forks)
    for p in totals:
        host = TestHost(ops)
        word = replay(planner.x, planner.y, planner.m+planner.n+1, p, host)
        assert word == plans[p] and host.calls == [v for v in totals[:-1] if v <= p]
        row['half'] += 2*len(word)
        row['calls'][mode] += len(host.calls)
    row['tables'][mode] += 1


def test_row(src, allowance):
    planner = Planner(src['x'], src['y'], allowance)
    vals = planner.feasible
    h, e = planner.H, planner.E
    row = dict(kind=src['kind'], x=src['x'], y=src['y'], half=0, states=planner.states,
               tables=dict(lamp=0, gate=0), calls=dict(lamp=0, gate=0),
               edges=[], counts=[], first=[])
    if not vals:
        return row

    def bounded(values, mode):
        blocks = []
        for b, ops in catalog(planner, values, 2, mode):
            assert len(b) <= 3
            inspect(planner, planner.plans(b), mode, row, ops)
            blocks.append(b)
        row['states'] += 2*len(values)+1
        assert sorted(p for block in blocks for p in block) == list(values)
        return blocks

    for l in vals:
        plans = planner.plans(range(l, h[l]+1))
        inspect(planner, plans, 'lamp', row)
        if src['kind'] == 'old':
            inspect(planner, plans, 'gate', row)
        if e[l] == h[l]:
            continue
        jump = planner.plans([l, *range(l+2, e[l]+1)])
        inspect(planner, jump, 'lamp', row)
        try:
            program(planner.x, planner.y, {l:jump[l], e[l]:jump[e[l]]}, 'gate')
        except ValueError as exc:
            assert str(exc) == 'a true gate must take T'
        else:
            raise AssertionError("unexpected gate admission")
        test = tuple(sorted(set([l-2,l-1,l,l+1,l+2,e[l]]).intersection(vals)))
        entry = dict(left=l, end=e[l], gate_pair=False, test=test)
        for mode in ('lamp', 'gate'):
            entry[mode] = bounded(test, mode)
            # Check both directions of the resource comparison.
            count = len(entry[mode])
            needed = minimum_checks(planner, test, count, mode)
            entry[mode+'_needed'] = needed
            row['states'] += 5*(2*len(test)+1)
            assert needed <= 2
        row['edges'].append(entry)
    if src['kind'] == 'long':
        row['long_gate'] = bounded(vals, 'gate')
        return row
    if len(vals) > 13:
        return row

    hist, first = Counter(), {}
    for mask in range(1, 1 << len(vals)):
        test = tuple(v for j, v in enumerate(vals) if mask & (1 << j))
        for k in range(len(test)):
            lamp, cost = _partition(test, h, e, k+1)
            simple = _ordered(test, h, e, k+1)
            gate = _ordered(test, h, h, k+1)
            row['states'] += cost + len(simple)+len(gate)
            assert row['states'] <= allowance
            assert sorted(p for block in lamp for p in block) == list(test)
            assert all(len(b) <= k+1 and b[-1] <= (h[b[0]] if b[0]+1 in b else e[b[0]])
                       for b in lamp)
            hist[k, len(lamp), len(simple), len(gate)] += 1
            if len(lamp) != len(simple) and k not in first:
                first[k] = [k, test, lamp, simple, gate]
    row['counts'] = [list(key)+[n] for key, n in sorted(hist.items())]
    row['first'] = [first[k] for k in sorted(first)]
    return row


def run():
    states = steps = 0
    with Path(__file__).with_name('labels.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = test_row(json.loads(line), 50_000_000-states)
            states += row['states']
            steps += row['half']
            assert states <= 50_000_000 and steps <= 20_000_000
            print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
