"""Score locked bits. Reconstruct the entire before/read/input/output/after trace."""
import json
from statistics import mean
from rig import HERE, TEST, WIRES, OPS, ATOMS, bits, delta, run

METHODS = ('zero', 'name', 'atoms', 'local', 'edge', 'union', 'renamed', 'restored')


def observe():
    rows = []
    for seed in TEST:
        x = bits(seed)
        for wire in WIRES:
            runs = {op: run(x, wire, op) for op in ('', *OPS)}
            rows.append(dict(seed=seed, x=x, wire=wire, runs=runs))
    return rows


def judgments(rows, locked):
    for row in rows:
        w, runs = row['wire'], row['runs']
        for op in OPS:
            truth = delta(runs[''][0], runs[op][0])
            for i, bit in enumerate(truth):
                p = locked['lanes'][str(i)]['wires'][w]['predictions'][op]
                yield row['seed'], w, op, str(i), int(bit), p


def groups(w, op, side):
    kind = 'single' if op in ATOMS else 'pair'
    yield 'all'
    yield kind
    yield w + '_' + kind
    yield w + '/' + op + '/' + side
    if w != '01':
        yield 'main' if kind == 'single' else 'rewired_pairs'
        yield ('self_' if w[int(side)] == side else 'other_') + kind
    if op.startswith('X'):
        yield 'clone' if kind == 'single' else 'clone_pair'


def tally(obs, random_scores):
    n = len(obs)
    result = {'n': n, 'ones': sum(y for y, p in obs)}
    for key in METHODS:
        fp = sum(y == 0 and p[key] == 1 for y, p in obs)
        fn = sum(y == 1 and p[key] == 0 for y, p in obs)
        result[key] = dict(errors=fp+fn, fp=fp, fn=fn)
    if random_scores:
        vals = [sum(y != int(p['random'][k]) for y, p in obs) for k in range(100)]
        result['random'] = dict(best=min(vals), mean=mean(vals), worst=max(vals),
                                le_edge=sum(v <= result['edge']['errors'] for v in vals),
                                errors=vals)
    return result


def score(rows, locked):
    buckets, per_seed, misses = {}, {}, []
    for seed, w, op, side, y, p in judgments(rows, locked):
        for key in groups(w, op, side):
            buckets.setdefault(key, []).append((y, p))
        if w != '01' and op in ATOMS:
            per_seed.setdefault(str(seed), []).append((y, p))
        wrong = [key for key in METHODS if y != p[key]]
        if wrong:
            misses.append([seed, w, op, side, y, wrong])
    return dict(groups={k: tally(v, '/' not in k) for k, v in buckets.items()},
                main_by_seed={k: tally(v, False) for k, v in per_seed.items()},
                counterexamples=misses)


def encode(rows):
    return ''.join(json.dumps(r, separators=(',', ':'))+'\n' for r in rows)


if __name__ == '__main__':
    locked = json.loads((HERE/'lock.json').read_text())
    rows = observe()
    result = score(rows, locked)
    for name, content in [('traces.jsonl', encode(rows)),
                          ('scores.json', json.dumps(result, separators=(',', ':'))+'\n')]:
        with (HERE/name).open('x') as f:
            f.write(content)
    print('group n ones', *METHODS, 'random(best mean worst <=edge)')
    for key, r in result['groups'].items():
        if '/' not in key:
            print(key, r['n'], r['ones'], *(r[m]['errors'] for m in METHODS),
                  *(r['random'][m] for m in ('best','mean','worst','le_edge')))
