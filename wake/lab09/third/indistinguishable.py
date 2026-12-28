"""Post hoc diagnostic. Hide only the time of the local write, never score as a forecast."""
from collections import defaultdict, Counter
import json
from boards import HERE, require
from clockwork import LABELS, TICKS


def signature(k, row):
    x, f, local, op, d, gate = k.split('/')
    a = row['actual']
    return x, f, op, d, gate, a['B'], a['received'], a['C'], row['cut']


def audit(runs):
    groups = defaultdict(list)
    for k, row in runs.items():
        groups[signature(k, row)].append(k)
    result = dict(groups=len(groups), cases=len(runs))
    result['histogram'] = {str(n): count for n, count in Counter(map(len, groups.values())).items()}
    ambiguous = []
    for metric in (*LABELS, 'first'):
        totals = Counter()
        for keys in groups.values():
            n = len(keys)
            require(len({k.split('/')[2] for k in keys}) == n, 'hidden timing keys')
            labels = [(runs[k]['first'],) if metric=='first' else runs[k]['truth'][metric] for k in keys]
            conflict = False
            for h, values in enumerate(zip(*labels), 1):
                frequencies = Counter(values)
                if len(frequencies)>1:
                    conflict = True
                    totals['ambiguous_cells'] += 1
                    totals['affected_judgments'] += n
                    totals['min_errors'] += n-max(frequencies.values())
            if conflict:
                totals['groups_with_conflict'] += 1
                totals['affected_cases'] += n
                if metric=='now':
                    ambiguous.append(keys)
        result[metric] = dict(totals)
    result['now_conflicts'] = ambiguous
    edge_only = Counter()
    for k, row in runs.items():
        for h in TICKS:
            if row['edge'][h-1] == '1' and row['truth']['now'][h-1] == '0':
                state = 'earlier_origin' if row['truth']['ever'][h-1] == '1' else 'no_origin_yet'
                edge_only[state] += 1
    result['edge_only_now'] = dict(edge_only)
    return result


if __name__ == '__main__':
    data = audit({row['key']: row for row in map(json.loads, (HERE/'traces.jsonl').read_text().splitlines())})
    print({k:v for k,v in data.items() if k!='now_conflicts'})
    with (HERE/'hidden.json').open('x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')
