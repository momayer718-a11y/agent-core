"""Closed-loop controls and eight-tick positive pressure tests."""
from replay import SOURCES, chain, check_file, csv_text, metrics, require, seed, step, visit_data

MODES = ('live', 'normal', 'fixed', 'empty', 'freeze', 'passive')


def controls():
    table, results = [], {}
    for mode in MODES:
        cells = list(chain(mode))
        results[mode] = metrics(cells)
        for r in cells:
            table.append(dict(mode=mode, **r, signal=6 if mode == 'fixed' else r['p1']))
    return table, results


def predictions(visits):
    matches = {}
    for actual, rule in zip(visits, chain(), strict=True):
        a = actual['a1']
        predicted = ('F' if a == 'G' else 'G') if actual['p1'] < 6 else a
        matches[actual['slot']] = (rule['a1'] == a, rule['a2'] == actual['a2'],
                                   predicted == actual['a2'])
    return dict(first=sum(a for a, b, c in matches.values()),
                second=sum(b for a, b, c in matches.values()),
                both=sum(a and b for a, b, c in matches.values()),
                conditional_misses=[i for i, (a, b, c) in matches.items() if not c])


def pressure():
    table = []
    results = {}
    for source in (*SOURCES, 'edge'):
        p, q, n = (12, 12, 0) if source == 'edge' else (6, seed(source), 0)
        for t in range(1, 9):
            p, q, n = step(p, q, n, 3)
            table.append(dict(source=source, tick=t, p=p, q=q, extreme=n))
            if n == 4:
                require(step(p, q, n, -3) == (p, q, n), 'failed absorption')
                break
        results[str(source)] = dict(cost=t, broken=int(n == 4), last_error=12-p)
    return table, results


def verify_controls():
    rows, _ = visit_data()
    table, results = controls()
    check_file('controls.csv', csv_text(table))
    stress, records = pressure()
    check_file('pressure.csv', csv_text(stress))
    for name, group in results.items():
        print(name, group)
    print('pressures', records)
    print('rule vs visits', predictions(rows))


if __name__ == '__main__':
    verify_controls()
