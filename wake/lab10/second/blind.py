"""Enumerate each chain's 256 strings. Suffixes weight earlier generations equally."""
from itertools import product
from replay import ARMS, SOURCES, check_file, csv_text, metrics, run_cell, seed


def enumerate_cells():
    buckets = {slot: [] for slot in range(1, 17)}
    for actions in product('FG', repeat=8):
        for index, source in enumerate(SOURCES):
            for arm_id, arm in enumerate(ARMS):
                q = seed(source)
                for g in range(4):
                    slot = 1 + 4*g + 2*index + arm_id
                    tape = actions[2*g:2*g+2]
                    r = run_cell(slot, q, tape=tape)
                    erased = run_cell(slot, seed(source), tape=tape)
                    r['d1'] = int(r['p1'] != erased['p1'])
                    r['d2'] = int(r['p2'] != erased['p2'])
                    buckets[slot].append(r)
                    if arm == 'keep':
                        q = r['q2']
    return buckets


def summarize(rows):
    return dict(**metrics(rows), changed_first=sum(r['d1'] for r in rows),
                changed_last=sum(r['d2'] for r in rows),
                max_last=max(r['p2'] for r in rows))


def blind():
    buckets = enumerate_cells()
    table = []
    for slot, group in buckets.items():
        r = group[0]
        qset = ' '.join(map(str, sorted({x['q0'] for x in group})))
        table.append(dict(slot=slot, source=r['source'], arm=r['arm'], g=r['g'],
                          openings=qset, **summarize(group)))
    cells = sum(buckets.values(), [])
    return table, dict(all=summarize(cells),
                       successors=summarize([r for r in cells if r['arm']=='keep' and r['g']>1]))


def verify_blind():
    table, result = blind()
    check_file('blind.csv', csv_text(table))
    print('blind', result)


if __name__ == '__main__':
    verify_blind()
