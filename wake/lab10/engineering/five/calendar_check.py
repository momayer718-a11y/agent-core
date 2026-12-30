"""Independent service calendar, policy replay and small-calendar enumeration.

No dependency on the primary mechanisms or accounting code.
"""

from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from itertools import product
import io


def require(ok, tag):
    if not ok:
        raise ArithmeticError(tag)


def phases(period, count):
    choices = []
    for b in range(2**period):
        if b.bit_count() != count or (b & (b << 1)) or (b & 1 and b >> (period - 1)):
            continue
        choices.append(tuple(t for t in range(5 * period) if b & (1 << (t % period))))
    return sorted(choices)


def hexword(values):
    return 'x' + ''.join(format(i, '02x') for i in values)


def decode(data):
    return tuple(bytes.fromhex(data[1:]))


def moves(row):
    return tuple(tuple(int(v) for v in row['wait_' + s][1:]) for s in 'ab')


def starts(row):
    return tuple(decode(row['start_' + s]) for s in 'ab')


def rows(evidence, name):
    return list(csv.DictReader(io.StringIO(evidence[name + '.csv'].decode('ascii'))))


def entries(arrivals, waits):
    at = tuple(x + y for x, y in zip(arrivals, waits))
    return at, sum(1 << t for t in at)


def schedule(gate, phase, left, right, cut=None):
    """Merge two lanes, consume only the lowest available bit at or after admission."""
    a, b = left[0], right[0]
    hits = left[1] & right[1]
    if gate == 'rigid':
        closed = 0
    elif gate == 'spring':
        closed = hits
    else:
        if cut is None:
            parts = (hits,)
        else:
            before = hits & ((1 << cut) - 1)
            parts = (before, hits ^ before)
        warm = 0
        for h in parts:
            warm |= h & ((h << 1) | (h << 2) | (h << 3) | (h << 4) | (h << 5))
        closed = ((hits if gate == 'memory' else warm) | (warm << 1))

    free = ~closed
    i = j = 0
    x, y = [], []
    m, n = len(a), len(b)
    while i < m or j < n:
        if j == n or (i < m and (a[i] < b[j] or
                                 (a[i] == b[j] and a[i] % 2 == phase))):
            t, dest = a[i], x
            i += 1
        else:
            t, dest = b[j], y
            j += 1
        free &= -1 << t
        dest.append((free & -free).bit_length() - 1)
        free &= free - 1
    return (tuple(x), tuple(y)), hits, closed


def oracle(mode, dates, returns, waits):
    if mode in ('now', 'erase') or not waits:
        return 0
    if mode == 'fixed':
        return 1
    if mode == 'revision' and len(returns) != len(waits):
        return 0
    context = [None]
    for k in range(1, len(dates)):
        context.append(dates[k] - dates[k-1])
    key = context[-2] if mode == 'mismatch' else context[-1]
    observations = ([], [])
    for i, end in enumerate(returns):
        if key == context[i]:
            observations[waits[i]].append(end - dates[i])
    a, b = observations
    x = Fraction(sum(a), len(a)) if a else 1
    y = Fraction(sum(b), len(b)) if b else 2
    return int(x > y)



class Decisions:
    """Check the same function on matching local records from different episodes."""

    def __init__(self):
        self.cache = {}
        self.calls = Counter()
        self.held = Counter()
        self.overrides = Counter()

    def replay(self, mode, dates, actions, begins, patch=None, pin=None):
        for p in (0, 1):
            for i, tick in enumerate(dates[p]):
                expect = mode
                if pin is not None and (p, i) == pin[:2]:
                    require(actions[p][i] == pin[2], "wrong pinned action")
                    self.overrides[pin[3]] += 1
                    continue
                prefix = dates[p][:i+1]
                ns = bisect_right(begins[p], tick-1)
                shown = tuple(k+1 for k in begins[p][:ns])
                prior = actions[p][:i]
                if patch and patch[0] == p and i >= patch[1]:
                    _, _, lo, hi = patch
                    require(ns >= hi, "edit precedes the receipt")
                    shown = shown[:lo] + tuple(t+1 for t in prefix[lo:hi]) + shown[hi:]
                if mode == 'erase':
                    prefix, shown, prior = (tick,), (), ()
                key = expect, prefix, shown, prior
                if key not in self.cache:
                    self.cache[key] = oracle(*key)
                require(self.cache[key] == actions[p][i], ('inconsistent choice', key))
                self.calls[expect] += 1
                self.held[expect] += actions[p][i]

    def summary(self):
        size = Counter(x[0] for x in self.cache)
        return [dict(policy=m, actions=self.calls[m], distinct=size[m],
                     waits=self.held[m], forced=self.overrides[m])
                for m in sorted(self.calls.keys() | self.overrides.keys())]


LABELS = ('joint', 'safe', 'hurt', 'one', 'hidden', 'trade', 'net')


def bill(arrays, times):
    result = []
    for arrivals, begins in zip(arrays, times):
        durations = [b-a+1 for a, b in zip(arrivals, begins)]
        result.append((sum(durations), max(durations), sum(t >= 4 for t in durations)))
    return result


def judge(reference, current, loss):
    win, hurt, net = [], False, 0
    for a, b in zip(reference, current):
        bad = b[0] > a[0] or b[1] > a[1] or b[2] > a[2]
        win.append(not bad and a[0] > b[0])
        hurt = hurt or bad
        net += a[0] - b[0]
    return (int(all(win)), int(all(win) and not loss), int(hurt),
            int(win[0] != win[1]), int(hurt and net > 0), int(loss and not net), net)


def match(record, expected):
    bad = [(k, record.get(k), v) for k, v in expected.items()
           if record.get(k) != str(v)]
    require(not bad, (record.get("case"), bad))


def changed(was, now):
    return any(t2 > t1 for old, new in zip(was, now) for t1, t2 in zip(old, new))


def check_run(row, gate, phase, dates, ref, *, cut=None):
    actions = moves(row)
    require(all(len(a) == len(d) and not a[0] and set(a) <= {0, 1}
                for a, d in zip(actions, dates)), 'action shape')
    ins = [entries(d, w) for d, w in zip(dates, actions)]
    actual, hits, closed = schedule(gate, phase, *ins, cut)
    end = max(max(series) for series in actual)+1
    stats = bill(dates, actual)
    losses, savings, outside = [], [], []
    spans = {'collide': 'x'+format(hits, 'x'), 'block': 'x'+format(closed, 'x'),
             'closed': closed.bit_count(), 'end': end,
             'idle': end - closed.bit_count() - sum(map(len, actual))}
    for p, s in enumerate(('a', 'b')):
        labels = []
        q = 0
        for k, a in enumerate(dates[p]):
            old, new = ref[p][k], actual[p][k]
            q += new - ins[p][0][k]
            if actions[p][k]:
                outside.append(a)
            if old > new:
                labels.append('f')
                savings.append(new + 1)
            elif old < new:
                labels.append('s')
                losses.append(old + 1)
            else:
                labels.append('.')
        values = ('w' + ''.join(str(x) for x in actions[p]), hexword(actual[p]),
                  ''.join(labels), sum(actions[p]), q, len(actions[p]), *stats[p])
        fields = 'wait start delta outside queue service total worst late'.split()
        spans.update({k + '_' + s: v for k, v in zip(fields, values)})
    spans.update(first=min(outside, default=''), gain=min(savings, default=''),
                 loss=min(losses, default=''))
    spans.update(zip(LABELS, judge(bill(dates, ref), stats, bool(losses))))
    match(row, spans)
    return actual, actions, hits


def check_totals(records, expected):
    totals = defaultdict(Counter)
    for gate, name, r in records:
        c = totals[gate, name]
        c['n'] += 1
        for k in (*LABELS, 'closed', 'end'):
            c[k] += int(r[k])
        c['no_wait'] += r['first'] == ''
        d = r['delta_a'] + r['delta_b']
        c['identical'] += d == '.'*len(d)
        c['faster'] += d.count('f')
        c['slower'] += d.count('s')
        for k in ('outside', 'queue', 'service', 'total', 'late'):
            c[k] += int(r[k+'_a']) + int(r[k+'_b'])
    require(len(expected) == len(totals), 'missing total group')
    for row in expected:
        match(row, totals.pop((row['gate'], row['arm'])))
    require(not totals, 'extra total group')


def check_shifts(record, gate, phase, dates, ref, trial):
    """Enumerate by position. Cache identical within-scene schedules only."""
    variants = []
    for d, policy in zip(dates, trial):
        cycle = policy[1:]
        variants.append([entries(d, (0,) + tuple(cycle[(i+j) % len(cycle)]
                                                 for i in range(len(cycle))))
                         for j in range(len(cycle))])
    table = {}
    bits = [0] * 6
    before = bill(dates, ref)
    values = []
    for place, (a, b) in enumerate(product(*variants)):
        key = a[1], b[1]
        if key not in table:
            s = schedule(gate, phase, a, b)[0]
            table[key] = judge(before, bill(dates, s), changed(ref, s))
        outcome = table[key]
        values.append(outcome[-1])
        for i, v in enumerate(outcome[:-1]):
            bits[i] |= v << place
    result = {'n': len(values), 'unique': len(table), 'net': sum(values)}
    if 'min_net' in record:
        result.update(min_net=min(values), max_net=max(values))
    for tag, flags in zip(LABELS, bits):
        result[tag] = flags.bit_count()
        result[tag + '_bits'] = 'x' + format(flags, 'x')
    match(record, result)
    return {k: result[k] for k in ('n', 'unique', *LABELS)}


def emit(data):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
    return f.getvalue().encode('ascii')
