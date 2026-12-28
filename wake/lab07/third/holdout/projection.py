"""Public holdout records, one command per event. Slot numbers restart here."""
from frozen import HERE, SOURCE, OLD, ORDER, EXPECTED, DROP, require, scores, decode, encode, fork
from itertools import accumulate
import json


def equal(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def describe(path):
    return dict(turn=next((i+1 for i in range(1, len(path)) if path[i] != path[i-1]), None),
                stop=len(path), x=sum(path))


def rebuild(slot, commands):
    require(type(slot) is int and 1 <= slot <= 12, 'slot')
    n, r, arm = ORDER[slot-1]
    require(type(commands) is str and commands.startswith('0') and commands.endswith('30')
            and set(commands) <= set('0123!'), 'sequence')
    path, events, closed = [], [], False
    for op in commands:
        ok = op == '0' or (not closed and (op == '3' or (op in '12' and len(path)<n)))
        if ok and op in '12':
            path.append(1 if op == '2' else -1)
        if ok and op == '3':
            closed = True
        events.append([ok, sum(path), scores(arm, path)[-1], n-len(path), int(closed)])
    ys = scores(arm, path)
    old_count = list(accumulate(OLD[arm])).count(sum(path))
    return dict(slot=slot, s=307, d=5, arm=arm, body=1, source=SOURCE[arm], budget=n,
                repeat=r, commands=commands, events=events, path=path, readings=ys,
                x=sum(path), harvest=ys[-1], gain=10*min(3, old_count),
                first_turn=describe(path)['turn'], rejected=sum(not e[0] for e in events),
                sealed=closed, returned=True)


def validate(rows, n=12):
    require(len(rows) == n, 'batch count')
    for slot, row in enumerate(rows, 1):
        require(equal(row, rebuild(slot, row['commands'])), 'inconsistent slot '+str(slot))


def load(n=12):
    rows = []
    for file in sorted(HERE.glob('batch*.jsonl')):
        start = len(rows)+1
        rows.extend(json.loads(line) for line in file.read_text().splitlines())
        require(file.name == f'batch{start:02d}-{len(rows):02d}.jsonl', 'batch name')
    validate(rows, n)
    return rows


def grade(v):
    code, arm, n = encode(v['path']), v['arm'], v['budget']
    actual = dict(**describe(v['path']), harvest=v['harvest'])
    result = dict(slot=v['slot'], arm=arm, budget=n, repeat=v['repeat'], path=code, **actual)
    for name, expected in [('reserve', EXPECTED[n][arm]), ('first_drop', DROP[arm])]:
        path = decode(expected)
        target = dict(**describe(path), harvest=scores(arm, path)[-1])
        result[name] = dict(path=expected, **target, exact=code == expected,
                            first_miss=fork(code, expected)['decision'],
                            matches={k: actual[k] == target[k] for k in target})
    return result
