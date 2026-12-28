"""Offline, read-only replay. Python 3.14 standard library only."""
import hashlib
import json
from collections import Counter
from field import require, compare, stamp
from visits import HERE, load, check, pairs, exact
from program import simulate, PAIRS
from boundary import sweep
from mechanism import explain


def negative_tests(rows):
    base = rows[17]
    prior = {k: v for k, v in rows.items() if k < 17}
    cases = {
        'unsealed': dict(commands=base['commands'][:-2]),
        'over_budget': dict(commands='0' + '2'*13 + '30'),
        'invalid_move': dict(commands='0x30'),
        'move_after_seal': dict(commands='03230'),
        'wrong_reading': dict(readings=[99]+base['readings'][1:]),
        'origin_instead_of_middle': dict(source=1),
        'wrong_body': dict(body=-1),
        'wrong_harvest': dict(harvest=35),
        'false_return': dict(returned=False),
        'duplicate': dict(slot=16),
        'wrong_path': dict(path=[0]),
        'wrong_type': dict(body=True),
    }
    check(base, prior)
    for name, patch in cases.items():
        try:
            check(dict(base, **patch), prior)
        except ValueError:
            continue
        raise ValueError('accepted ' + name)
    # A read after a divergent action must not count as advance information.
    require(compare([1], [-1], [8, 12], [8, 15])['early'], 'prefix control')
    require(compare([], [1], [8], [8, 15])['stop'], 'stop control')
    return list(cases)


def actual(rows):
    group = {(v['s'], v['b']): v for v in rows.values()}
    contrasts = list(pairs(rows))
    third = []
    for s in range(101, 105):
        o, k, b, t = (group[s, arm] for arm in 'OKBT')
        third.append(dict(s=s, x=t['x'], gain=t['gain'],
                          along_O=t['end']*o['trace'], along_K=t['end']*k['trace'],
                          same_side_O=t['end']==o['end'], same_side_K=t['end']==k['end'],
                          same_side_B=t['end']==b['end'], same_path_K=t['path']==k['path'],
                          same_grid_OK=stamp(o['path'])==stamp(k['path'])))
    counts = Counter()
    for v in rows.values():
        counts['events'] += len(v['commands'])
        counts['moves'] += len(v['path'])
        counts['rejected'] += len(v['rejected'])
        counts['local_positive'] += bool(v['path']) and v['path'][0] == v['body']
        counts['same_side_as_first'] += bool(v['path']) and v['end'] == v['path'][0]
        counts['best'] += v['best']
    for a in contrasts:
        for key in ('early', 'switch', 'stop'):
            counts[a['pair']+'_'+key] += a[key]
        counts[a['pair']+'_changed'] += a['action'] is not None
    return dict(counts=counts, contrasts=contrasts, third=third)


def programs():
    result, ledger = simulate()
    require(exact(result, json.loads((HERE/'controls.json').read_text())), 'control totals')
    require(ledger == (HERE/'routes.jsonl').read_text(), 'route mismatch')
    parsed = [json.loads(line) for line in ledger.splitlines()]
    index = {tuple(row[:5]): row[5:] for row in parsed}
    require(len(index) == len(parsed) == 12288, 'seed grid')
    delayed = sum(v != index[p, m, d, 2, s] for (p, m, d, lag, s), v in index.items()
                  if lag == 0)
    totals = {}
    for a in result['cells']:
        c = totals.setdefault(a['policy']+'_'+a['mode'], Counter())
        c['rows'] += a['n']
        for key in PAIRS:
            for kind in ('_changed', '_switch'):
                c[key+kind] += a['counts'][key+kind]
    extra, data = sweep(ledger)
    require(data == (HERE/'boundary.jsonl').read_text(), 'exhaustive ledger mismatch')
    return dict(rows=len(index), cells=len(result['cells']), groups=totals,
                legacy=result['legacy'], delay_pairs=len(index)//2, delay_changes=delayed,
                supplementary=extra, mechanism=explain(data))


def calculate():
    rows = load()
    observed = actual(rows)
    rejected = negative_tests(rows)
    results = programs()
    files = sorted(p for p in HERE.iterdir() if p.name != 'summary.json'
                   and p.suffix in ('.jsonl', '.json', '.py'))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    c = observed['counts']
    return dict(
        status='complete', planned=20,
        returned=sum(v['returned'] for v in rows.values()),
        sealed=sum(v['sealed'] for v in rows.values()),
        scope='实访四个起源，各五席。主程序 48 格各 256 对，复用种子。另穷举 960 个方向与几何时机组合。',
        finding=f"四图保留对镜像有 {c['KM_changed']}/4 对决定分叉，其中 {c['KM_stop']}/4 对仅一方先收，换侧 {c['KM_switch']}/4。",
        question='在同一峰距内独立改变身体朝向和旧痕末端，并给第三代加入净地重写对照，还会只改变采收时点吗？',
        replay='python3.14 -B wake/lab07/second/replay.py',
        observed=observed, program=results, rejected_mutations=rejected, sha256=hashes)


if __name__ == '__main__':
    result = calculate()
    require(exact(result, json.loads((HERE/'summary.json').read_text())), 'summary mismatch')
    print('PASS', result['returned'], 'returns,', result['sealed'], 'sealed,',
          result['observed']['counts']['events'], 'events,', result['program']['rows'],
          'paired rows,', sum(a['n'] for a in result['program']['supplementary'].values()),
          'supplementary cases,', len(result['rejected_mutations']), 'mutations rejected')
