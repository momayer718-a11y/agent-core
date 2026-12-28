"""Replay the public choices. Dispatch and actual returns require local evidence."""
import csv
import io
import json
from rig import HERE

START = {11: '1100', 23: '1010', 37: '0110', 59: '0011'}
HEADER = 'slot,seed,shared,order,base,read,flip,seal,errors'


def flip(x, a):
    if a == 0:
        return x
    return x[:a-1] + str(1-int(x[a-1])) + x[a:]


def best(x, order):
    def value(a):
        y = flip(x, a)
        if order == 1:
            return y[:2].count('1')
        return sum(u != v for u, v in zip(y, y[1:]))
    scores = list(map(value, range(5)))
    return [a for a in range(5) if scores[a] == max(scores)]


def replay(text):
    header, *rows = list(csv.reader(io.StringIO(text)))
    if header != HEADER.split(',') or len(rows) != 16:
        raise ValueError('visit schema or count')
    records = {}
    optimal = [0, 0]
    for n, row in enumerate(rows):
        seed = list(START)[n//4]
        base = START[seed]
        shared = int((n//4 + n//2 % 2) % 2 == 0)
        turn = n%2 + 1
        read = base
        if turn == 2 and shared:
            read = base[0] + rows[n-1][7][1] + base[2:]
        if len(row) != 9 or row[:6] != list(map(str, (n+1, seed, shared, turn, base, read))):
            raise ValueError('slot, condition or read')
        if row[6] not in list('01234') or row[8] != '0':
            raise ValueError('action or denial')
        a = int(row[6])
        y = flip(read, a)
        if row[7] != y:
            raise ValueError('invalid seal')
        optimal[turn-1] += int(a in best(read, turn))
        if turn == 2:
            first = rows[n-1][7]
            contact = read != base
            records.setdefault(str(seed), {})['shared' if shared else 'cut'] = dict(
                first=first, read=read, action=a, final=y, contact=contact,
                undo=contact and y==base, blocked=first!=base and not contact,
                optimal_read=best(read, 2), optimal_base=best(base, 2),
                only_optimal_after=a in best(read, 2) and a not in best(base, 2))
    totals = {}
    for arm in ('shared', 'cut'):
        totals[arm] = {k: sum(pair[arm][k] for pair in records.values())
                       for k in ('contact', 'undo', 'blocked', 'only_optimal_after')}
    for key in ('action', 'final'):
        totals[key+'_diff'] = [s for s, pair in records.items()
                               if pair['shared'][key] != pair['cut'][key]]
    return dict(rows=len(rows), optimal=optimal, totals=totals, records=records)


if __name__ == '__main__':
    data = replay((HERE/'visits.csv').read_text())
    print(json.dumps(data, indent=1))
    with (HERE/'visits.json').open('x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')
