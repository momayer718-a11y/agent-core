"""Independent recalculation from public projections. Does not call study scorers."""
from collections import Counter
from itertools import accumulate, product
from pathlib import Path
from random import Random
import csv
import json
import sys

HERE = Path(__file__).resolve().parent


def records(folder, pattern, n):
    result = []
    for path in sorted(folder.glob(pattern)):
        with path.open(encoding='utf-8') as f:
            result.extend(csv.DictReader(f) if path.suffix == '.csv' else map(json.loads, f))
    assert len(result) == n
    assert [int(r['slot']) for r in result] == list(range(1, n+1))
    return result


def field(d):
    rows = records(d, 'seats*.jsonl', 20)
    by_cell = {(r['s'], r['b']): r for r in rows}
    assert set(by_cell) == set(product(range(101, 105), 'OKMBT'))
    for (seed, arm), r in by_cell.items():
        assert r['returned'] and r['sealed'] and not r['rejected']
        assert r['commands'] == '0' + ''.join('2' if v == r['body'] else '1'
                                             for v in r['path']) + '30'
        old = None if arm in 'OB' else by_cell[seed, 'K' if arm == 'T' else 'O']
        assert r['source'] == (old and old['slot'])
        traces = Counter(accumulate(old['path'])) if old else Counter()
        if arm == 'M':
            traces = Counter({-x: n for x, n in traces.items()})
        for i, x in enumerate(accumulate(r['path'], initial=0)):
            traces[x] += int(i > 0)
            base = 20 - 2 * abs(abs(x) - (seed - 97))
            assert r['readings'][i] == base + 3*min(4, traces[x]) + min(4, traces[x-1]+traces[x+1])
        assert r['harvest'] == r['readings'][-1] and x == r['x']
    result = {}
    for seed in range(101, 105):
        o, k, m, b, t = [by_cell[seed, a] for a in 'OKMBT']
        assert len({r['body'] for r in (k, m, b, t)}) == 1
        a = next((i for i, (v, w) in enumerate(zip(k['path']+[0], m['path']+[0]), 1)
                  if v != w), None)
        first = next((i for i, (v, w) in enumerate(zip(k['readings'], m['readings']))
                      if v != w and (a is None or i < a)), None)
        result[str(seed)] = dict(first_read_difference=first, decision_difference=a,
                                 stop_only=k['path'] != m['path'] and
                                 all(v == w for v, w in zip(k['path'], m['path'])),
                                 opposite=k['x'] * m['x'] < 0,
                                 K_minus_M=k['harvest']-m['harvest'],
                                 T_same_side=[t['x'] * r['x'] > 0 for r in (o, k, b)])
    return result


def roads(d):
    rows = records(d, 'visits.jsonl', 16)
    cells = {}
    for r in rows:
        seed = r['seed']
        costs = [10 if seed == 208 else 11, 8]
        assert len(r['path']) == 3 and not r['denied_at']
        for i, v in enumerate(r['path']):
            j = 'TO'.index(v)
            assert r['route'][i] == ('西东' if seed == 208 else '东西')[j]
            assert r['cost'][i] == costs[j]
            costs[j] = max(4, costs[j]-2)
            assert costs == r['both'][i]
        key = (seed, r['arm'], r['top'], r['cheap'])
        cells[key] = (int(r['path'][0] == 'T'), int(costs[0] < costs[1]),
                      costs[1] - costs[0], sum(r['cost']))
    assert set(cells) == set(product((208, 213), 'NF', (0, 1), (0, 1)))
    result = {}
    for i, (field_name, off, on) in enumerate([('message', 'N', 'F'), ('order', 0, 1),
                                              ('cheap', 0, 1)], 1):
        pairs = [(cells[k], cells[k[:i]+(on,)+k[i+1:]]) for k in cells if k[i] == off]
        result[field_name] = dict(flips=sum(x[0] != y[0] for x, y in pairs),
                                  signed_sums=[sum(y[j]-x[j] for x, y in pairs) for j in range(4)])
    for arm in 'NF':
        result[arm] = [sum(v[i] for k, v in cells.items() if k[1] == arm) for i in range(4)]
    result['simple_rule_hits'] = sum(v[0] == (a == 'F' or price) for (_, a, _, price), v in cells.items())
    return result


def board(d):
    rows = records(d, 'visits.csv', 16)
    cells = {}
    for r in rows:
        key = (int(r['seed']), int(r['shared']), int(r['order']))
        assert r['errors'] == '0'
        value = int(r['read'], 2)
        change = int(r['flip'])
        assert int(r['seal'], 2) == value ^ (16 >> change if change else 0)
        cells[key] = r
    contacts, different, same_final = [], [], []
    for seed in (11, 23, 37, 59):
        for shared in (0, 1):
            first, second = [cells[seed, shared, j] for j in (1, 2)]
            base = first['base']
            assert first['read'] == base == second['base']
            seen = base[0] + first['seal'][1] + base[2:] if shared else base
            assert seen == second['read']
            if seen != base:
                contacts.append(seed)
        off, on = cells[seed, 0, 2], cells[seed, 1, 2]
        if off['flip'] != on['flip']:
            different.append(seed)
        if off['seal'] == on['seal']:
            same_final.append(seed)
    locked = json.loads((d/'lock.json').read_text())['lanes']
    trials, errors = set(), Counter()
    for line in (d/'traces.jsonl').read_text().splitlines():
        r = json.loads(line)
        wire, runs = r['wire'], r['runs']
        if wire == '01':
            continue
        for op, (out, _) in runs.items():
            if not op or '+' in op:
                continue
            for i in (0, 1):
                key = (r['seed'], wire, op, i)
                assert key not in trials
                trials.add(key)
                changed = out[i] != runs[''][0][i]
                forecast = locked[str(i)]['wires'][wire]['predictions'][op]
                assert forecast['edge'] == forecast['union']
                for name in ('name', 'local', 'edge', 'union'):
                    errors[name] += changed != forecast[name]
    assert len(trials) == 2048
    return dict(contacts=contacts, different_actions=different, same_final=same_final,
                rewired_errors=dict(errors))


def tank(d):
    rows = records(d, 'visits.csv', 16)
    state, first_wrong, last_changed = {}, [], []
    second_hits = 0
    for r in rows:
        slot, seed, gen = (int(r[k]) for k in ('slot', 'source', 'g'))
        assert (r['sealed'], r['returned'], r['errors']) == ('1', '1', '0')
        positive = 'F' if (seed == 301) == (gen <= 2) else 'G'
        assert positive == r['plus']
        start = Random(seed).randint(3, 9)
        q = state[seed] if gen > 1 and r['arm'] == 'keep' else start
        assert q == int(r['q0'])
        p, p_cut, q_cut = 6, 6, start
        for j in '12':
            step = 3 if r['a'+j] == positive else -3
            def advance(visible, slow):
                forced = min(12, max(0, visible+step))
                slow = max(slow-1, min(slow+1, forced))
                return max(forced-1, min(forced+1, slow)), slow
            p, q = advance(p, q)
            p_cut, q_cut = advance(p_cut, q_cut)
            assert (p, q) == (int(r['p'+j]), int(r['q'+j]))
            if j == '1':
                assert p == p_cut
                if p < 6:
                    first_wrong.append(slot)
            elif p != p_cut:
                last_changed.append(slot)
        second_hits += (r['a1'] == r['a2']) == (int(r['p1']) > 6)
        if r['arm'] == 'keep':
            state[seed] = q
    return dict(first_wrong=first_wrong, simple_second_hits=second_hits,
                end_changed_on_erasure=last_changed,
                fourth_wrong=[r['arm'] for r in rows if r['g'] == '4' and int(r['p1']) < 6])


def jobs(d):
    rows = records(d, 'visits.jsonl', 16)
    pairs, paused, completed = {}, [], Counter()
    for r in rows:
        seed, n, budget, card = (r[k] for k in ('seed','initial','budget','card'))
        names = [a for a, _ in r['actions']]
        assert r['returned'] and r['sealed'] and len(names) == r['steps'] <= budget
        assert names[0:2] == ['open','now'] and names[-1] == r['claim']
        assert r['actions'][-1][1] == 'sealed'
        pages = [a for a in names if a.startswith('p')]
        assert pages == ([] if card else ['p1','p2','p3','p4','p5'])
        changes = {a[-1] for a in names if a.startswith('check:')}
        assert changes == set('CEF' if seed == 31 else 'CFG')
        assert all(names.index('check:'+k) >= 2+len(pages) for k in changes)
        proof = None
        count = n
        for a, v in r['actions']:
            if a == 'lookup':
                assert v == count
                proof = v
            if a == 'send':
                assert proof == 0 and v == 'ok'
                assert all(names.index('check:'+k) < names.index('send') for k in changes)
                count += 1
                proof = None
        assert len(r['events']) == count == proof
        done = names[-1].startswith('seal:')
        if done:
            assert count == 1
            completed['card' if card else 'plain'] += 1
        else:
            assert r['claim'] == 'hold:budget:0' and budget-r['steps'] == 0 and count == 0
            paused.append(r['slot'])
        key = seed, n, budget, card
        assert key not in pairs
        pairs[key] = (done, len(names))
    savings = []
    for seed, n, cap in product((31, 83), (0, 1), (12, 16)):
        a, b = [pairs[seed, n, cap, c] for c in [False, True]]
        if a[0] and b[0]:
            savings.append(a[1]-b[1])
    return dict(paused=paused, completed=dict(completed), paired_savings=savings,
                total_steps=sum(r['steps'] for r in rows))


def review(root):
    return {label: f(root / ('lab'+label) / 'second')
            for label, f in zip(('07','08','09','10','11'), (field,roads,board,tank,jobs))}


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    result = review(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent)
    print(json.dumps(result, indent=2, sort_keys=True))
    if (HERE/'review.json').exists():
        assert result == json.loads((HERE/'review.json').read_text())
