"""A complete replay may have a nonperiodic lead-in.

Simulate two boards and record the second board's infinite output. Bits refer
to successive eligible reversals. Cloning a recording never reads the beam.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from ledger import primitive, period, require, save, words


def normal(history, begin):
    loop = history[begin:]
    loop = loop[:period(loop)]
    head = history[:begin]
    while head and head[-1] == loop[-1]:
        head = head[:-1]
        loop = loop[-1]+loop[:-1]
    return head, loop


@lru_cache(None)
def switches(depth, d, other):
    # The board on the right follows a delayed lift or an external motion.
    w = depth+1
    low = (1 << w)-1
    masks = []
    second = []
    for line in range(1 << w):
        a = line if (line >> d) & 1 else low ^ line
        b = low ^ line
        if other >= 0:
            value = (line >> other) & 1
            second.append(str(value))
            if value:
                b = line
        masks.append(a | (b << w))
    return masks, second


def operate(x, before, d, bits, j=-1, tape=None, log=None):
    # Time zero is not an eligible reversal, irrespective of the prehistory.
    depth, n, k = len(before), len(x), len(bits)
    w = depth+1
    base = (1 << w)-1
    outside = base << w
    links = base | outside
    masks, real = switches(depth, d, j)
    if tape is not None:
        source = tape[0]+tape[1]
        rewind = len(tape[0])
    height_log = int(before, 2)
    memory = (1 << depth)-1
    emitted = []
    q = cursor = used = 0
    spring = -1
    states = {}
    for t in range(100001):
        state = (q, height_log, links, spring, used, cursor, t == 0)
        if state in states:
            require(used == k and (links & base) == 1 << d,
                    (x, before, d, bits, j, state))
            if j != -1:
                require(links >> w == 1 << j, (x, before, d, j, bits, links))
                return normal(''.join(emitted), states[state]), t
            return links >> w, t
        if t == 100000:
            raise RuntimeError(('cut', x, before, d, bits, j, tape))
        states[state] = t
        a = int(x[q])
        line = (height_log << 1) | a
        agreement = masks[line]
        if j == -1:
            z = source[cursor]
            if z == '1':
                agreement ^= outside
            cursor += 1
            if cursor == len(source):
                cursor = rewind
        else:
            z = real[line]
            emitted.append(z)
        keep = agreement & links
        hold = False
        wind = ''
        if keep != links:
            spring = a
        elif spring == 1-a:
            hold, spring = True, -1
        if t and a != (height_log & 1) and not hold and used < k:
            wind = bits[used]
            hold = wind == '1'
            used += 1
        if log is not None:
            log.append((t, q, a, z, links, keep, int(hold), wind))
        links = keep
        height_log = line & memory
        q = q if hold else (q+1) % n
    raise RuntimeError('tick ceiling')


HEADER = ('x,history,d,k,choices,distinct,collisions,largest,tied,lead,loop,'
          'matching,common,max_two_real,max_fixed,max_shared')
STATS = ('depth,k,cases,recordings,distinct,shared_tapes,top1,top2,top3,top4,'
         'fixed_hits,shared_hits,trials,max_two_real,max_fixed,max_shared')


def challenge(x, history, d, k):
    events = defaultdict(dict)
    bank = list(words(k)) if k else ['']
    twin = {}
    limits = [0]*3
    for j in range(len(history)+1):
        known = set()
        for key, bits in enumerate(bank):
            record, length = operate(x, history, d, bits, j)
            limits[0] = max(limits[0], length)
            require(record not in known, ('one delay, two choices', x, d, j, k))
            known.add(record)
            require(key not in events[record], ('one choice, two delays', x, d, j, k))
            events[record][key] = j
            if j == d:
                twin[key] = record
    best = min(events, key=lambda r: (-len(events[r]), len(r[0]), len(r[1]), *r))
    target = events[best]
    high = len(target)
    ties = sum(len(v) == high for v in events.values())
    collisions = sum(len(v) > 1 for v in events.values())
    accepted, common = [], 0
    for key, bits in enumerate(bank):
        retained, cost = operate(x, history, d, bits, tape=best)
        limits[1] = max(limits[1], cost)
        predicted = (1 << target[key]) if key in target else 0
        require(retained == predicted, ('substitution', x, history, d, bits, best))
        if retained:
            accepted.append(str(key)+'/'+str(retained.bit_length()-1))
        other, cost = operate(x, history, d, bits, tape=twin[key])
        limits[2] = max(limits[2], cost)
        require(other == (1 << d), ('shared', x, history, d, bits, other))
        common += bool(other)
    require(len(accepted) == high, (x, history, d, k))
    return (x, history, d, k, len(bank), len(events), collisions, high, ties,
            *best, ' '.join(accepted), common, *limits)


def sweep(verbose=False):
    detail = []
    counts = defaultdict(Counter)
    primary = extras = 0
    for n in range(2, 6):
        for x in primitive(n):
            for depth in range(1, 4):
                for history in words(depth):
                    for d in range(depth+1):
                        for k in range(8):
                            row = challenge(x, history, d, k)
                            detail.append(row)
                            c = counts[depth, k]
                            c['cases'] += 1
                            num = (depth+1)*row[4]
                            primary += num
                            extras += row[4]
                            c['recordings'] += num
                            c['distinct'] += row[5]
                            c['shared_tapes'] += row[6]
                            c['top'+str(row[7])] += 1
                            c['fixed_hits'] += row[7]
                            c['shared_hits'] += row[12]
                            c['trials'] += row[4]
                            for name, val in zip(('max_two_real', 'max_fixed', 'max_shared'),
                                                 row[13:], strict=True):
                                c[name] = max(c[name], val)
        if verbose:
            print('checked n through', n, len(detail), primary, extras, flush=True)
    require((len(detail), primary, extras) == (19200, 2193000, 612000), 'totals')
    summary = [(*key, *(v[k] for k in STATS.split(',')[2:]))
               for key, v in sorted(counts.items())]
    return [('replays', HEADER, detail), ('exposure', STATS, summary)]


if __name__ == '__main__':
    tables = sweep(True)
    save(tables)
    print(STATS)
    for r in tables[-1][2]:
        print(*r)
