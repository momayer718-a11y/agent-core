"""Diagnostic replays of the existing exhaustive rows, with no new subjects."""
import json
from collections import Counter
from field import readings, compare, require
from boundary import trial


def explain(data):
    totals = Counter()
    examples = {}
    for line in data.splitlines():
        row = json.loads(line)
        d, length, label = row['d'], row['length'], row['condition']
        u = {'K0': length, 'K1': length+1}.get(label, 0)
        v = {'T0': length, 'T1': length+1, 'T2': length+2}.get(label, 0)
        k, b, t, c = trial(d, length, row['signs'], u, v)
        for h, (p, ys), show in [([row['signs'][0]]*length, k, u), ([], b, u),
                                  (k[0], t, v), (b[0], c, v)]:
            require(ys == readings(d, h, p, show), 'independent score check')
        for name, ((p, a), (q, z)) in [('KB', (k, b)), ('TC', (t, c))]:
            check = compare(p, q, a, z)
            meta = row[name]
            require(all(check[j] == meta[j] for j in ('action', 'signal', 'delta')),
                    'prefix mismatch')
            if not meta['action']:
                continue
            i = meta['action'] - 1
            require(i > 0 and ((a[i] < a[i-1]) != (z[i] < z[i-1])), 'turn trigger')
            totals[name + '_trigger'] += 1
            if name != 'TC':
                continue
            totals['TC_switch'] += check['switch']
            # Row = inherited field, column = route taken.
            matrix = [[readings(d, h[0], path, v)[-1] for path in (p, q)] for h in (k, b)]
            require(matrix[0][0] == a[-1] and matrix[1][1] == z[-1], 'matrix')
            if label == 'full':
                totals['full_action_'+str(i+1)] += 1
                totals['full_lower'] += a[-1] < z[-1]
                totals['full_same'] += a[-1] == z[-1]
                totals['full_higher'] += a[-1] > z[-1]
            if row['signs'] == [1, 1, 1] and (d, length, label) in (
                    (7, 6, 'full'), (7, 4, 'T2'), (6, 5, 'full'), (6, 3, 'full')):
                examples[f'{d}_{length}_{label}'] = dict(
                    signal=meta['signal'], action=i+1, T=a[i-1:i+1], C=z[i-1:i+1],
                    end=meta['end'], matrix=matrix)
    return dict(totals=totals, examples=examples)
