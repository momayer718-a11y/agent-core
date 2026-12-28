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
