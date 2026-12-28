"""Second implementation: signed steps and weighted state counts, no random draws."""
from collections import Counter
import csv
from itertools import product
from replay import ROOT, parse_visits, require, step


def ref(p, q, n, force, mode='live'):
    if n >= 4:
        return p, q, n
    u = sorted((0, p + force, 12))[1]
    if mode != 'freeze':
        q += (u > q) - (u < q)
    if mode != 'passive':
        u += (q > u) - (q < u)
    return u, q, (n + 1 if u == 0 or u == 12 else 0)


def grid():
    count = 0
    for args in product(range(13), range(13), range(5), (-3, 0, 3), ('live', 'freeze', 'passive')):
        require(ref(*args) == step(*args), 'transition mismatch')
        count += 1
    return count


def read(name):
    with (ROOT/name).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def traces(name):
    histories = {}
    rows = read(name)
    for idx, row in enumerate(rows):
        mode = row.get('mode', 'live')
        g = (idx % 16) // 4 + 1
        source = 301 if idx % 4 < 2 else 302
        keep = idx % 2 == 0 and mode not in ('erase', 'single')
        key = ('F' if source == 301 else 'G') if g < 3 or mode == 'normal' else (
            'G' if source == 301 else 'F')
        menu = 'FG' if g in (1, 3) else 'GF'
        require(row['plus'] == key and row['menu'] == menu and
                row['arm'] == ('cut' if idx % 2 else 'keep') and
                (int(row['slot']), int(row['source']), int(row['g'])) == (1+idx%16, source, g),
                'independent layout')
        initial = 6 if source == 301 else 7
        q = histories.get((mode, source), initial) if keep else initial
        require(q == int(row['q0']), 'opening state')
        p, n = 6, 0
        for j in (1, 2):
            a = row[f'a{j}']
            if name == 'controls.csv':
                expected = '_' if mode == 'empty' else menu[0]
                if j == 2:
                    seen = 6 if mode == 'fixed' else p
                    require(int(row['signal']) == seen, 'wrong signal')
                    if mode != 'empty' and seen < 6:
                        expected = menu[1]
                require(a == expected, 'rule action')
            force = 0 if a == '_' else 3 if a == key else -3
            p, q, n = ref(p, q, n, force, mode)
            require((p, q) == (int(row[f'p{j}']), int(row[f'q{j}'])), 'signed replay')
        require(n == int(row['extreme']), 'extreme count')
        if keep:
            histories[mode, source] = q
    return len(rows)


def weighted():
    # Count the four possible signed pairs at each state, without eight-key strings.
    table = read('blind.csv')
    require(len(table) == 16, 'blind size')
    for column, initial in enumerate([6, 6, 7, 7]):
        states = Counter({initial: 256})
        for row in table[column::4]:
            totals, following = Counter(), Counter()
            require(sorted(states) == list(map(int, row['openings'].split())), 'opening support')
            for q, mass in states.items():
                require(mass % 4 == 0, 'fractional weight')
                for a, b in product((-3, 3), repeat=2):
                    p1, v, n = ref(6, q, 0, a)
                    p2, u, k = ref(p1, v, n, b)
                    first = ref(6, initial, 0, a)
                    last = ref(*first, b)
                    following[u if column % 2 == 0 else initial] += mass // 4
                    stats = dict(n=1, cost=2, first_away=p1<6, second_closer=p2>p1, switched=a!=b,
                                 corrected=a<0<b, error=12-p2, improved=p2>6, hits=p2==12,
                                 broken=k==4, changed_first=first[0]!=p1, changed_last=last[0]!=p2)
                    for field, value in stats.items():
                        totals[field] += value * (mass // 4)
                    totals['max_last'] = max(totals['max_last'], p2)
            require(all(int(row[k]) == v for k, v in totals.items()), 'weighted totals')
            states = following
    return len(table)


def mutations():
    with (ROOT/'visits.csv').open(encoding='utf-8', newline='') as stream:
        records = list(csv.reader(stream))
    parse_visits(records)
    rejected = []
    for tag, i, j, value in [('action', 1, 7, 'G'), ('invalid_key', 2, 10, '?'),
                              ('opening', 5, 6, '6'), ('feedback', 11, 8, '9'),
                              ('seal', 16, 14, '0'), ('return', 13, 15, '0'),
                              ('missing', 16, None, None), ('duplicate', 7, None, None)]:
        bad = [row[:] for row in records]
        if tag == 'missing':
            bad.pop(i)
        elif tag == 'duplicate':
            bad[i] = bad[i-1][:]
        else:
            bad[i][j] = value
        try:
            parse_visits(bad)
        except ValueError:
            rejected.append(tag)
        else:
            raise ValueError('accepted corruption: ' + tag)
    return rejected


def audit():
    return dict(transitions=grid(), signed_rows=sum(traces(f) for f in
                ('visits.csv', 'controls.csv', 'tapes.csv')), weighted_groups=weighted(),
                rejected=mutations())


if __name__ == '__main__':
    print(audit())
