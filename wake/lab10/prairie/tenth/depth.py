"""Capacity sweep, including controls that ignore or reverse the load."""
from collections import Counter
from hook import History, distance, rotate, words, write


def play(tape, order, cap, rule='empty'):
    queue, held, p = order, '', 0
    path, seen, misses = [], {}, []
    n = len(tape)
    while True:
        z = (queue, held, p)
        if z in seen:
            return History(path, seen[z], misses)
        if len(path) == 100000:
            raise RuntimeError(('cutoff', tape, order, cap, rule))
        seen[z] = len(path)
        path.append(z)
        x = queue[0]
        queue = queue[1:]
        miss = x != tape[p]
        misses.append(miss)
        if held:
            if x == held[0] and len(held) < cap:
                held += x
            else:
                queue += x+held
                held = ''
        elif rule == 'all' or (rule == 'empty' and miss) or (rule == 'full' and not miss):
            held = x
        else:
            queue += x
        p = (p+1) % n


def examine(tape, order, cap, rule='empty'):
    u = play(tape, order, cap, rule)
    start, period, misses, steady = u.summary()
    if rule == 'empty' and not misses:
        q, held, p = u.path[start]
        assert not held and q == rotate(tape, p)
    return start, period, misses, steady


def stats(n, cap, rule, r, previous, err, rotation, c):
    start, period, losses, steady = r
    c['count'] += 1
    c['perfect'] += int(not losses)
    c['learned'] += int(not losses and err > 0)
    c['formed'] += int(not losses and not rotation)
    c['gain'] += int(previous is not None and previous[2] and not losses)
    c['lost'] += int(previous is not None and not previous[2] and bool(losses))
    c['slower'] += int(previous is not None and 0 <= previous[3] < steady)
    c['worse'] += int(losses*n > err*period)
    for name, value in [('enter', start), ('period', period), ('steady', steady)]:
        c[name] = max(c.get(name, -1), value)


COLUMNS = ['count', 'perfect', 'learned', 'formed', 'gain', 'lost',
           'slower', 'worse', 'enter', 'period', 'steady']
SUMMARY = 'n,cap,rule,'+','.join(COLUMNS)


def header(keys):
    return 'n,tape_id,order_id,'+','.join(f'{col}_{k}' for k in keys
                                         for col in ('enter','period','loss','steady'))


def sweep():
    totals = []
    shallow, deep, control = [], [], []
    count = 0
    for n in range(3, 10):
        counter = {k: Counter() for k in [*range(1, n), 'all', 'full']}
        for bag in words(n).values():
            for tape in bag:
                for order in bag:
                    idx = n, int(tape, 2), int(order, 2)
                    err = distance(order, tape)
                    rotation = tape in order+order
                    main, other = [], []
                    prev = None
                    for key, c in counter.items():
                        count += 1
                        if count > 5000000:
                            raise RuntimeError('denominator limit')
                        if isinstance(key, int):
                            result = examine(tape, order, key)
                            main.extend(result)
                            stats(n, key, 'empty', result, prev, err, rotation, c)
                            prev = result
                        else:
                            result = examine(tape, order, n-1, key)
                            other.extend(result)
                            stats(n, n-1, key, result, None, err, rotation, c)
                    main += ['']*(32-len(main))
                    shallow.append((*idx, *main[:16]))
                    deep.append((*idx, *main[16:]))
                    control.append((*idx, *other))
        for k, c in counter.items():
            rule, cap = ('empty', k) if isinstance(k, int) else (k, n-1)
            totals.append((n, cap, rule, *(c[name] for name in COLUMNS)))
    return [('shallow', header(range(1, 5)), shallow),
            ('deep', header(range(5, 9)), deep),
            ('inverted', header(['all','full']), control),
            ('capacity', SUMMARY, totals)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    print(SUMMARY)
    for row in tables[-1][2]:
        print(*row)
