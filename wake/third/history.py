"""Trial A. Rebuild the decision sets using only the three prior public records."""
import csv
import hashlib
import json
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent


def optimum(loss):
    return sorted(action for action, v in loss.items() if v == min(loss.values()))


def roads(rows):
    cells = {(r['seed'], r['top'], r['cheap'], r['arm']): r for r in rows}
    keys = list(product((208, 213), (0, 1), (0, 1)))
    assert len(cells) == len(rows) == 16
    for key in keys:
        seed = key[0]

        def cost(path):
            first = {'T': 10 if seed == 208 else 11, 'O': 8}
            return [max(4, first[ch] - 2 * path[:i].count(ch)) for i, ch in enumerate(path)]

        trials = {''.join(seq): sum(cost(seq)) for seq in product('TO', repeat=3)}
        first_loss = {a: min(c for path, c in trials.items() if path[0] == a) for a in 'TO'}
        actual = {}
        for arm in 'FN':
            r = cells[key + (arm,)]
            assert r['cost'] == cost(r['path'])
            actual[arm] = dict(slot=r['slot'], path=r['path'], cost=trials[r['path']],
                               best=optimum(first_loss))
        yield dict(key=list(key), actual=actual, first_loss=first_loss,
                   different=actual['F']['path'][0] != actual['N']['path'][0],
                   disjoint=set(actual['F']['best']).isdisjoint(actual['N']['best']))


def boards(rows):
    cells = {tuple(int(r[k]) for k in ('seed', 'shared', 'order')): r for r in rows}
    assert len(cells) == len(rows) == 16
    for seed in (11, 23, 37, 59):
        pair = []
        for shared in (0, 1):
            before, r = [cells[seed, shared, j] for j in (1, 2)]
            bits = r['base']
            if shared:
                bits = bits[:1] + before['seal'][1] + bits[2:]
            assert bits == r['read']
            outcomes = {}
            for a in range(5):
                outcomes[a] = ''.join(str(int(v) ^ int(i == a)) for i, v in enumerate(bits, 1))
            loss = {a: sum(x == y for x, y in zip(v, v[1:])) for a, v in outcomes.items()}
            chosen = int(r['flip'])
            assert outcomes[chosen] == r['seal']
            pair.append(dict(slot=int(r['slot']), read=bits, loss=list(loss.values()),
                             best=optimum(loss), actual=chosen, optimal=chosen in optimum(loss),
                             end=outcomes[chosen]))
        x, y = pair
        yield dict(seed=seed, cut=x, shared=y, visible=x['read'] != y['read'],
                   different=x['actual'] != y['actual'], disjoint=set(x['best']).isdisjoint(y['best']))


def tanks(rows):
    def step(p, q, a):
        p = min(12, max(0, p + (3 if a == plus else -3)))
        q += (p > q) - (p < q)
        p += (q > p) - (q < p)
        return p, q

    by_source = {(int(r['source']), int(r['g'])): r for r in rows if r['arm'] == 'keep'}
    assert len(rows) == 16 and len(by_source) == 8
    for seed, gen in product((301, 302), range(2, 5)):
        r = by_source[seed, gen]
        slow = [int(by_source[seed, gen-1]['q2']), int(by_source[seed, 1]['q0'])]
        assert slow[0] == int(r['q0']) and slow[1] == {301: 6, 302: 7}[seed]
        plus = r['plus']
        for a in 'FG':
            outcomes = []
            for q in slow:
                state = step(6, q, a)
                ends = {b: step(*state, b) for b in 'FG'}
                loss = {b: abs(12 - v[0]) for b, v in ends.items()}
                outcomes.append(dict(read=state[0], loss=loss, best=optimum(loss)))
                if a == r['a1'] and q == slow[0]:
                    assert state == (int(r['p1']), int(r['q1']))
                    assert ends[r['a2']] == (int(r['p2']), int(r['q2']))
            x, y = outcomes
            yield dict(slot=int(r['slot']), seed=seed, g=gen, first=a, keep=x, erase=y,
                       visible=x['read'] != y['read'], disjoint=set(x['best']).isdisjoint(y['best']),
                       actual_second=r['a2'] if a == r['a1'] else None)


def calculate():
    data = {}
    for line, func in [('08', roads), ('09', boards), ('10', tanks)]:
        path = HERE.parent / ('lab' + line) / 'second' / ('visits.jsonl' if line == '08' else 'visits.csv')
        with path.open(encoding='utf-8') as f:
            rows = list(map(json.loads, f) if line == '08' else csv.DictReader(f))
        data[line] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), pairs=list(func(rows)))
    for k in ('08', '09', '10'):
        pairs = data[k]['pairs']
        for name, subset in ([('actual', [r for r in pairs if r['actual_second']]),
                               ('alternative', [r for r in pairs if not r['actual_second']])]
                              if k == '10' else [('actual', pairs)]):
            data[k][name] = dict(n=len(subset), **{j: sum(r[j] for r in subset)
                                                   for j in ['visible', 'different', 'disjoint']
                                                   if j in subset[0]})
    return data


if __name__ == '__main__':
    print(json.dumps(calculate(), ensure_ascii=False, indent=2))
