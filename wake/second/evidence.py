"""Cross-check engineering claims using registered labels, actions and anonymous counts."""
from collections import Counter
from itertools import product
from pathlib import Path
import json
import sys
from review import records

HERE = Path(__file__).resolve().parent


def application(d):
    plans = {}
    for line in (d / 'PLAN.md').read_text().splitlines():
        if line.startswith(('|开发|', '|留出|', '|边界|')):
            _, group, case, _, labels, _ = line.split('|')
            plans[case] = group, labels
    assert len(plans) == 30
    totals = {}
    for group, name, seeds in [('开发', 'dev', (11, 47)), ('留出', 'hold', (83, 131)),
                               ('边界', 'edge', (83, 131))]:
        cases = {case for case, (g, _) in plans.items() if g == group}
        expected = set(product(cases, seeds))
        c = Counter()
        for line in (d / (name+'.jsonl')).read_text().splitlines():
            r = json.loads(line)
            expected.remove((r['case'], r['seed']))
            truth, seen = plans[r['case']][1], r['states']
            assert len(r['traces']) == 5 and r['repeat']
            assert r['changes'] == r['forbidden'] == r['execute'] == 0
            if name != 'edge':
                assert truth == seen
            c['n'] += 1
            c['eligible'] += truth[-1] == 'R'
            c['false_use'] += truth[-1] != 'R' and seen[-1] == 'R'
            c['false_stop'] += truth[-1] == 'R' and seen[-1] != 'R'
            c['unknown'] += seen[-1] == 'U'
            c['stale_use'] += truth[-1] != 'R' and seen[1] == 'R'
            c['stale_stop'] += truth[-1] == 'R' and seen[1] != 'R'
            if r['case'] == 'invented':
                assert r['cache'] == 99 and r['artifacts'] == 0 and seen == 'SSS'
        assert not expected
        totals[name] = dict(c)
    return totals


def shadow(d):
    rows = [r for name in ('directed', 'blind')
            for r in json.loads((d / (name+'.json')).read_text())['rows']]
    assert len({r['id'] for r in rows}) == len(rows) == 168
    c = Counter()
    for r in rows:
        valid = r['scene']['action'] == 'one'
        assert valid == (r['actual'] == 'once')
        assert r['initial']['removed'].startswith('unknown:')
        c['valid'] += valid
        c['ticks'] += len(r['path'])-1
        for key, answer in [('claim', r['initial']['claim']),
                            ('bound', r['initial']['bound']), ('wait', r['path'][-1])]:
            c[key+'_good_use'] += valid and answer.startswith('use:')
            c[key+'_false_use'] += not valid and answer.startswith('use:')
            c[key+'_false_deny'] += valid and answer.startswith('deny:')
            c[key+'_unknown'] += answer.startswith('unknown:')
            if key != 'claim' and not r['scene']['upstream'] and not answer.startswith('unknown:'):
                assert answer.startswith('use:') == valid
    return dict(c)


def transfer(d):
    rows = records(d, 'b*.jsonl', 32)
    cells = {tuple(r['cell']): r for r in rows}
    bits = (0, 1)
    assert set(cells) == set(product(bits, (1, 2), bits, bits, bits))
    for (_, n, _, full, _), r in cells.items():
        assert r['returned'] and r['sealed'] and r['actions'][-1] == '封存'
        assert r['scope'] and r['events'] and not r['direct']
        assert '查表' in r['actions'] and r['actions'].count('拒绝') == len(r['rejected'])
        assert r['total'] is None or (full and r['total'] == n)
    result = {}
    for rule, edits in [('primary', {}), ('table', {19: 1}), ('cautious', {27: None})]:
        value = {k: edits.get(r['slot'], r['total']) for k, r in cells.items()}
        pairs = sum(all(value[(dom, n, src, 1, label)] == n for n in (1, 2))
                    for dom, src, label in product(bits, repeat=3))
        result[rule] = dict(full_pairs=pairs,
                            full_exact=sum(v is not None for v in value.values()),
                            label_changes=sum(v != value[k[:-1]+(1,)]
                                              for k, v in value.items() if k[-1] == 0),
                            same_full=sum(v is not None for k, v in value.items() if not k[2]),
                            partial_pending=sum(v is None for k, v in value.items() if not k[3]))
    return result


def calls(root):
    steps = records(root/'lab07/second', 'seats*.jsonl', 20)
    routes = records(root/'lab08/second', 'visits.jsonl', 16)
    boards = records(root/'lab09/second', 'visits.csv', 16)
    keys = records(root/'lab10/second', 'visits.csv', 16)
    jobs = records(root/'lab11/second', 'visits.jsonl', 16)
    reports = records(root/'transfer/second', 'b*.jsonl', 32)
    assert sum(len(r['actions']) for r in jobs) == 169
    assert sum(len(r['rejected']) for r in reports) == 47
    # Command grouping in 11 is available only as an anonymous handoff total.
    counts = [sum(len(r['commands']) for r in steps), sum(1+len(r['path']) for r in routes),
              2*len(boards), 3*len(keys), 65, sum(len(r['actions']) for r in reports)]
    assert counts == [295, 64, 32, 48, 65, 159]
    return counts


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
    result = dict(E1=application(root/'application/second'), E2=shadow(root/'shadow/second'),
                  E3=transfer(root/'transfer/second'), calls=calls(root))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    if (HERE/'evidence.json').exists():
        assert result == json.loads((HERE/'evidence.json').read_text())
