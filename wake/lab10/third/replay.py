"""Validate public choices by reconstructing all copies from the first eight paths."""
import csv
from device import ARMS, ROOT, assignment, bar, calibration, csv_text, optimum, peer, require, signal, verify

FIELDS = ('slot seed source arm opening target bar commands first read_at choose_at '
          'after end residue cost actions calls errors sealed returned').split()


def inputs():
    with (ROOT/'visits.csv').open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == FIELDS, 'header')
        return list(reader)


def source_paths(rows):
    require(len(rows) >= 8, 'missing sources')
    cases = {(r['source'], r['path']): r for r in calibration()[0]}
    return [cases[i, row['commands']] for i,row in enumerate(rows[:8], 1)]


def contrasts(first):
    out = []
    for item in first:
        i, q = item['source'], item['q']
        r, _, _ = assignment(i)
        other = first[peer(i)-1]['q']
        costs = r.costs(q)
        out.append(dict(source=i, seed=r.seed, q=q, other=other, old=r.old, cup=r.p,
                        menu=r.menu, J=r.doses['J'], K=r.doses['K'], target=r.target,
                        cost_J=costs['J'], cost_K=costs['K'], best=optimum(costs),
                        peer_best=optimum(r.costs(other)),
                        opportunity=int(q != other and optimum(costs) != optimum(r.costs(other))
                                        and min(costs.values()) == min(r.costs(other).values()) == 1
                                        and costs['J'] != costs['K'] and
                                        r.costs(other)['J'] != r.costs(other)['K'])))
    return out


def rebuild(rows, count=32):
    require(len(rows) == count and 8 <= count <= 32, 'row count')
    for slot, row in enumerate(rows, 1):
        require(list(row) == FIELDS and row['slot'] == str(slot), 'order or duplicate')
        commands = row['commands']
        allowed = ('QU','QN','EU','EN') if slot <= 8 else ('J','K','MJ','MK')
        require(commands in allowed, 'action or timing')
    first = source_paths(rows)
    pairs = contrasts(first)
    out = []
    for slot, row in enumerate(rows, 1):
        r, j, arm = assignment(slot)
        commands = row['commands']
        read = commands.startswith('M')
        q, other = pairs[j-1]['q'], pairs[j-1]['other']
        pre = post = None
        if arm == 'source':
            opening, target = r.tank, r.goal(j)
            end, residue, cost = (first[j-1][k] for k in ('cup','q','cost'))
        else:
            opening, target = q, r.target
            pre, post = signal(arm, q, other)
            end = r.p + q + r.doses[commands[-1]]
            residue, cost = 0, 1+abs(target-end)
        expected = dict(slot=slot, seed=r.seed, source=j, arm=arm, opening=opening, target=target,
                        bar=pre, commands=commands, first=commands[int(read)],
                        read_at=1 if read else None, choose_at=1+int(read), after=post,
                        end=end, residue=residue, cost=cost, actions=2 if slot<=8 else 1,
                        calls=len(commands), errors=0, sealed=1, returned=1)
        require({k: '' if v is None else str(v) for k,v in expected.items()} == row,
                'contradiction at slot '+str(slot))
        out.append(expected)
    return out, first, pairs


def rejection_tests():
    rows = inputs()
    rebuild(rows)
    tests = [('duplicate', 3, 'slot', '3'), ('missing', 31, None, None),
             ('source action', 0, 'commands', 'EN'), ('clone', 8, 'opening', '5'),
             ('late leak', 10, 'bar', '9'), ('wrong wire', 8, 'bar', '9'),
             ('after decision read', 9, 'commands', 'JM'), ('unlogged query', 15, 'read_at', '1'),
             ('key', 11, 'commands', 'MK'), ('fee', 17, 'cost', '5'),
             ('seal', 31, 'sealed', '0'), ('return', 29, 'returned', '0')]
    rejected = []
    for name, index, key, value in tests:
        altered = [row.copy() for row in rows]
        if key is None:
            del altered[index]
        else:
            altered[index][key] = value
        try:
            rebuild(altered)
        except ValueError:
            rejected.append(name)
        else:
            raise ValueError('undetected: '+name)
    return rejected


if __name__ == '__main__':
    rows, first, pairs = rebuild(inputs())
    verify('pairs.csv', csv_text(pairs))
    print(len(rows), 'replayed, rejected', rejection_tests())
