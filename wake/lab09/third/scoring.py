"""Paired prefix errors, opportunities and the forecast partitions."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from boards import HERE, require
from clockwork import cases, observe, LABELS, TICKS
from predict import METHODS


def eligible(c, h):
    if h < c.f + c.d:
        return 'early'
    if '1' not in c.gate[c.f+c.d-1:h]:
        return 'blocked'
    return 'opportunity'


def tally(rows):
    result = dict(n=len(rows), positives=sum(y for y, _, _ in rows),
                  edge_only=sum(raw and not y for y, _, raw in rows),
                  origin_only=sum(y and not raw for y, _, raw in rows))
    for i, m in enumerate(METHODS):
        fp = sum(not y and p[i] for y, p, _ in rows)
        fn = sum(y and not p[i] for y, p, _ in rows)
        result[m] = dict(errors=fp+fn, fp=fp, fn=fn)
    result['different'] = {METHODS[i]+'/'+METHODS[j]: sum(p[i]!=p[j] for _, p, _ in rows)
                           for i, j in combinations(range(len(METHODS)), 2)}
    result['same_all'] = sum(len(set(p)) == 1 for _, p, _ in rows)
    return result


def evaluate(lock):
    buckets = {m: defaultdict(list) for m in LABELS}
    forecasts = lock['forecasts']
    runs, first = {}, {}
    for c in cases(False):
        key = c.key()
        r = observe(c)
        pred = forecasts[key]
        run = dict(r, group=c.group())
        run['edge'] = ''.join(str(int(a!=b)) for a,b in zip(r['actual']['C'],r['cut']))
        run['opportunity'] = [eligible(c,h) for h in TICKS]
        run['predicted_first'] = {m: (pred[m]['ever'].find('1')+1 or None) for m in METHODS}
        run['partitions'] = {}
        for label in LABELS:
            signatures = []
            for h in TICKS:
                truth = int(r['truth'][label][h-1])
                raw = int('1' in run['edge'][:h]) if label=='ever' else int(run['edge'][h-1])
                codes = ''.join(pred[m][label][h-1] for m in METHODS)
                signatures.append(codes)
                row = (truth, list(map(int, codes)), raw)
                for group in ('all', c.group(), eligible(c,h), 'gate_'+c.gate,
                              'delay_'+str(c.d), 'h'+str(h), 'op_'+c.op):
                    buckets[label][group].append(row)
            run['partitions'][label] = signatures
        runs[key] = run
    require(set(runs)==set(forecasts) and len(runs)==768, 'forecast coverage')
    for group in ('all','new_gate','new_delay','both'):
        subset = [r for r in runs.values() if group=='all' or r['group']==group]
        first[group] = dict(n=len(subset), histogram=dict(Counter(str(r['first']) for r in subset)),
                            errors={m:sum(r['first']!=r['predicted_first'][m] for r in subset)
                                    for m in METHODS})
    labels = {label: {g: tally(rows) for g,rows in strata.items()} for label,strata in buckets.items()}
    return runs, dict(method_order=list(METHODS), first=first, **labels)


if __name__ == '__main__':
    runs, result = evaluate(json.loads((HERE/'lock.json').read_text()))
    with (HERE/'traces.jsonl').open('x') as f:
        for key, row in runs.items():
            f.write(json.dumps(dict(key=key, **row), separators=(',', ':'))+'\n')
    with (HERE/'scores.json').open('x') as f:
        json.dump(result, f, indent=1)
        f.write('\n')
    print(result['first'])
    print('group n positives edge_only origin_only', *METHODS, 'same_all')
    for metric in LABELS:
        print(metric)
        for g in ('all','new_delay','new_gate','both','early','blocked','opportunity','op_K','op_L','op_H','h6'):
            row = result[metric][g]
            print(g,row['n'],row['positives'],row['edge_only'],row['origin_only'],
                  *(row[m]['errors'] for m in METHODS),row['same_all'])
        print(result[metric]['all'])
