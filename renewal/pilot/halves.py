"""Count what the two fixed rain rankings can display. No new participants."""
from itertools import combinations
from pathlib import Path
import json
from loam import check
from loam.surface import require, dump
from . import lines, pages, world as w


def support(order, region):
    visible = [p for p in order if p in region][:18]
    guess = lines.lines(visible)
    simple = bool(guess and set(guess[2]) == region)
    direct = set(sorted(region, key=order.index)[:18])
    r = {p//10 for p in direct}
    c = {p%10 for p in direct}
    manual = (len(r)==5 and len(c)>5 and all(p//10 in r for p in region) or
              len(c)==5 and len(r)>5 and all(p%10 in c for p in region))
    require(simple==manual and direct == set(visible), 'different decoding')
    return int(simple)


def inventory():
    orders = json.loads((w.HERE/'orders.json').read_text())['rain']
    records = []
    for axis in ('y','x'):
        for nums in combinations(range(10),5):
            expr = ' or '.join(f'{axis}=={n}' for n in nums)
            a = frozenset(i for i in w.BOARD if (i//10 if axis=='y' else i%10) in nums)
            require(len(a)==50 and set(check.independent(expr, dict(fruit=[],cost=0))['picks'])==a,
                    'invalid row set')
            status = {str(b): [support(orders[f'{b}-3'], w.BOARD-a),
                               support(orders[f'{b}-4'], a)] for b in (1,2)}
            records.append(dict(axis=axis, indices=list(nums), readable=status, mask=a))
    require(len(set(t['mask'] for t in records))==len(records)==504, 'duplicate halves')
    return records


def export(records):
    return ''.join(dump({k:v for k,v in t.items() if k!='mask'})+'\n' for t in records)


def summary(records, visits):
    for axis in ('y','x','both'):
        data = [t for t in records if t['axis']==axis or axis=='both']
        hits = [{i for i,t in enumerate(data) if all(t['readable'][b])} for b in '12']
        yield (axis, len(data), len(hits[0]), len(hits[1]), len(hits[0]&hits[1]))
    for k,t in sorted(visits.items()):
        if k[:5]!='01-2-':
            continue
        y = set(t['answer']['picks'])
        f = set(t['view']['fruit'])
        same_area = [u for u in records if len(u['mask'])==len(y)]
        same_n = [u for u in same_area if len(u['mask']&f)==len(y&f)]
        same_f = [u for u in same_n if (u['mask']&f)==(y&f)]
        yield (k, len(same_area), len(same_n),sum(all(u['readable']['1']) for u in same_n),
               len(same_f), sum(all(u['readable']['1']) for u in same_f),
               sum(u['mask']==y and all(u['readable']['1']) for u in records))


if __name__ == '__main__':
    a = inventory()
    require(export(a)==Path(__file__).with_name('halves.jsonl').read_text(), 'census mismatch')
    for row in summary(a,pages.replay()):
        print(*row)
