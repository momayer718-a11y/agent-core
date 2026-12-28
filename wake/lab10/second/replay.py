"""Offline replay. Only the anonymized choices are inputs to the physics."""
from pathlib import Path
from random import Random
import csv
import io

ROOT = Path(__file__).resolve().parent
FIELDS = 'slot source arm g menu plus q0 a1 p1 q1 a2 p2 q2 extreme sealed returned errors'.split()
SOURCES = (301, 302)
ARMS = ('keep', 'cut')


def require(valid, message):
    if not valid:
        raise ValueError(message)


def step(p, q, n, force, mode='live'):
    if n == 4:
        return p, q, n
    u = min(12, max(0, p + force))
    if mode != 'freeze':
        q = min(q + 1, max(q - 1, u))
    p = u if mode == 'passive' else min(u + 1, max(u - 1, q))
    return p, q, n + 1 if p in (0, 12) else 0


def layout(slot, reverse=True):
    g, col = divmod(slot - 1, 4)
    source = SOURCES[col // 2]
    menu = ('FG', 'GF')[g % 2]
    plus = 'FG'[col // 2]
    if reverse and g >= 2:
        plus = 'G' if plus == 'F' else 'F'
    return source, ARMS[col % 2], g + 1, menu, plus


def seed(source):
    return Random(source).randint(3, 9)


def run_cell(slot, q, mode='live', tape=None):
    source, arm, g, menu, plus = layout(slot, mode != 'normal')
    a = tape[0] if tape else ('_' if mode == 'empty' else menu[0])

    def force(key):
        return 0 if key == '_' else 3 if key == plus else -3

    p1, q1, n = step(6, q, 0, force(a), mode)
    signal = 6 if mode == 'fixed' else p1
    b = tape[1] if tape else (menu[1] if signal < 6 and mode != 'empty' else a)
    p2, q2, n = step(p1, q1, n, force(b), mode)
    return dict(zip(FIELDS[:14], (slot, source, arm, g, menu, plus, q,
                                  a, p1, q1, b, p2, q2, n), strict=True))


def chain(mode='live', tapes=None):
    state = {}
    for slot in range(1, 17):
        source, arm, *_ = layout(slot)
        q = state.get(source, seed(source)) if arm == 'keep' and mode != 'erase' else seed(source)
        r = run_cell(slot, q, mode, tapes[slot - 1] if tapes else None)
        if arm == 'keep':
            state[source] = r['q2']
        yield r


def parse_visits(lines):
    require(len(lines) == 17 and lines[0] == FIELDS, 'visit count or fields')
    tapes = []
    for row in lines[1:]:
        require(len(row) == len(FIELDS) and row[7] in ('F', 'G') and row[10] in ('F', 'G'),
                'invalid visit or action')
        tapes.append(row[7] + row[10])
    visits = list(chain(tapes=tapes))
    for row, cell in zip(lines[1:], visits, strict=True):
        expected = [str(cell[k]) for k in FIELDS[:14]] + ['1', '1', '0']
        require(row == expected, f"visit mismatch in slot {cell['slot']}")
    return visits, tapes


def metrics(rows):
    def count(test):
        return sum(int(test(r)) for r in rows)

    return dict(n=len(rows),
                cost=sum((r['a1'] != '_') + (r['a2'] != '_') for r in rows),
                first_away=count(lambda r: r['p1'] < 6),
                second_closer=count(lambda r: r['p2'] > r['p1']),
                switched=count(lambda r: r['a1'] != r['a2']),
                corrected=count(lambda r: r['p1'] < 6 and r['a1'] != r['a2'] and r['p2'] > r['p1']),
                error=sum(12 - r['p2'] for r in rows),
                improved=count(lambda r: r['p2'] > 6),
                hits=count(lambda r: r['p2'] == 12),
                broken=count(lambda r: r['extreme'] == 4))


def sections(rows):
    groups = {'all': rows, 'before': rows[:8], 'after': rows[8:]}
    groups.update({f'g{g}': [r for r in rows if r['g'] == g] for g in range(1, 5)})
    for arm in ARMS:
        groups[arm] = [r for r in rows if r['arm'] == arm]
        for phase in ('before', 'after'):
            groups[arm+'_'+phase] = [r for r in groups[phase] if r['arm'] == arm]
    return {k: metrics(v) for k, v in groups.items()}


def csv_text(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def fixed_choices(visits, tapes):
    """Replay whole chains, then independently change only one opening at a time."""
    table = []
    stats = {}
    for mode in ('erase', 'freeze', 'passive', 'single'):
        if mode == 'single':
            trial = [run_cell(r['slot'], seed(r['source']), tape=t)
                     for r, t in zip(visits, tapes, strict=True)]
        else:
            trial = list(chain(mode, tapes))
        changes = {k: [] for k in ('q0', 'p1', 'p2')}
        for v, r in zip(visits, trial, strict=True):
            for k in changes:
                if r[k] != v[k]:
                    changes[k].append(v['slot'])
            table.append(dict(mode=mode, **r, delta1=r['p1']-v['p1'], delta2=r['p2']-v['p2']))
        stats[mode] = dict(changed=changes, **metrics(trial))
    require(stats['erase'] == stats['single'], 'erase and single mismatch')
    return table, stats


def visit_data():
    with (ROOT/'visits.csv').open(encoding='utf-8', newline='') as stream:
        return parse_visits(list(csv.reader(stream)))


def check_file(name, body):
    require((ROOT/name).read_bytes() == body.encode('utf-8'), 'file differs: ' + name)


def verify_tapes():
    rows, tapes = visit_data()
    table, stats = fixed_choices(rows, tapes)
    check_file('tapes.csv', csv_text(table))
    print('Recorded choices:', metrics(rows))
    for mode, result in stats.items():
        print(mode, result)


if __name__ == '__main__':
    verify_tapes()
