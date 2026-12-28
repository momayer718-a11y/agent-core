"""Negative controls and crosschecks for the published batch projection."""
from copy import deepcopy
from field import require, compare, scan, terrain
from seats import validate, comparisons
import independent


def verify(rows):
    require(len(rows) == 24, 'missing seat')
    prior = {}
    for row in rows:
        validate(row, prior)
        prior[row['slot']] = row
    result = comparisons(prior)
    require(independent.actual(prior, result) == 24, 'independent visits')
    return prior, result


def challenge(data):
    rows = list(data.values())
    cases = {}
    cases['missing'] = rows[:-1]
    cases['duplicate'] = rows[:8]+[rows[7]]+rows[9:]
    cases['out_of_order'] = rows[:4]+[rows[5], rows[4]]+rows[6:]
    for key, value in (('source', 1), ('arm', 'C'), ('body', -1), ('slot', 1),
                       ('budget', 11), ('sealed', False), ('returned', False),
                       ('harvest', 999), ('rejected', 1), ('path', [0]),
                       ('commands', '0'+'2'*11+'30')):
        bad = deepcopy(rows)
        bad[16][key] = value
        cases['wrong_'+key] = bad
    bad = deepcopy(rows)
    bad[16]['events'][2][2] += 1
    cases['forged_reply'] = bad
    bad = deepcopy(rows)
    bad[16]['readings'][1] += 10
    cases['uncleared_origin'] = bad
    rejected = []
    for name, bad in cases.items():
        try:
            verify(bad)
        except ValueError:
            rejected.append(name)
        else:
            raise ValueError('accepted ' + name)
    # Protective checks for timing, including an apparent signal after the fork.
    early = compare([1, 1], [1, -1], [0, 1, 9], [0, 1, 5])
    require(early['early'] and early['signal'] is None, 'post-choice leakage')
    stop = compare([1], [1, -1], [0, 1], [0, 2, 5])
    require(stop['kind'] == 'stop' and not stop['both_continue'], 'stop timing')
    last = compare([1]*10, [1]*10, [0]*11, [0]*10+[1])
    require(last['remaining'] == 0 and not last['both_continue'], 'late signal')
    # Saturation can mask different landing counts.
    base = terrain(307, 5)
    require(scan(base, [1, -1]*3, [1, -1]) == scan(base, [1, -1]*4, [1, -1]),
            'saturation')
    return rejected
