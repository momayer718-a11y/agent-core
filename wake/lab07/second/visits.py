"""Audit isolated returns using only the de-identified rows, in launch order."""
import json
from pathlib import Path
from field import require, reconstruct, compare, setup, readings, first_diff

HERE = Path(__file__).resolve().parent


def exact(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def check(row, prior):
    slot = len(prior) + 1
    expected = reconstruct(slot, row['commands'], prior)
    expected.update(returned=True, sealed=True, rejected=[])
    require(exact(row, expected), f'inconsistent record at slot {slot}')


def load(n=20):
    prior = {}
    for file in sorted(HERE.glob('seats*.jsonl')):
        start = len(prior) + 1
        for line in file.read_text().splitlines():
            row = json.loads(line)
            check(row, prior)
            prior[row['slot']] = row
        require(file.name == f'seats{start:02d}-{len(prior):02d}.jsonl', 'batch bounds')
    require(len(prior) == n, 'wrong seat count')
    return prior


def pairs(prior):
    groups = {(v['s'], v['b']): v for v in prior.values()}
    for s in range(101, 105):
        for b in 'MB':
            if (s, b) not in groups or (s, 'K') not in groups:
                continue
            k, j = groups[s, 'K'], groups[s, b]
            a = compare(k['path'], j['path'], k['readings'], j['readings'])
            a['aligned'] = groups[s, 'O']['trace'] * (k['end'] - j['end'])
            for first, second in ((k, j), (j, k)):
                _, old = setup(second['slot'], prior)
                ys = readings(first['d'], old, first['path'])
                a[first['b']] = dict(signal=first_diff(first['readings'], ys),
                                     own_minus_swap=first['harvest'] - ys[-1])
            yield dict(s=s, pair='K'+b, **a)


if __name__ == '__main__':
    import sys
    data = load(int(sys.argv[1]) if len(sys.argv) > 1 else 20)
    print('verified', len(data))
    for result in pairs(data):
        print(result)
