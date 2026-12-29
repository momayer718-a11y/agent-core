"""Independent event forecast for a moving history of beam heights.

Project a complete constant-speed future. Each possible delay sees this
future shifted and prefixed by its own piece of the past. Jump to the
first broken band, armed release or remaining reversal opportunity.
"""
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement
from math import gcd, lcm
from audit_motion import WIDTH, FULL, cams, phases, check, same, read, projected, external


@lru_cache(16384)
def stationary(x, q, speed, depth):
    word, clock, p = projected(x, q, speed)
    back = int(''.join(x[(q-i*speed) % len(x)] for i in range(depth, 0, -1)), 2)
    return word, clock, p, back


@lru_cache(2048)
def program(head, loop):
    # Before settling the replay can have a finite lead-in.
    check(len(head)+len(loop)**2+4 < WIDTH, (head, loop))
    extension = head+loop*(WIDTH+1)
    return tuple(int(extension[i:i+WIDTH], 2) for i in range(len(head)+len(loop)))


def trial(x, past, true, air=(), rule='bend', pin=False, bits=None, record=None):
    depth = len(past)
    history = int(past, 2)
    n = len(x)
    second = bits is not None
    roll = (1 << depth)-1
    boards = len(true)+len(air)+(record is not None)
    if pin:
        links = [(i, true[0]) for i in range(boards)]
    else:
        links = [(i, d) for i in range(boards) for d in range(depth+1)]
    t = q = held = cleared = used = 0
    mark = None
    path = ''
    if record is not None:
        head, tail = record
        sequence = program(head, tail)
        lead, other_period = len(head), len(tail)
    else:
        lead, other_period = 0, lcm(*(len(v) for v in air))
    check(max(depth, lead)+lcm(n, other_period) <= WIDTH, (depth, lead, n, other_period))
    while t < 100000:
        speed = len(links) if rule == 'bundle' else 1
        wave, clock, p, back = stationary(x, q, speed, depth)
        views = [wave]
        for j in range(1, depth+1):
            views.append((wave >> j) | ((history & ((1 << j)-1)) << (WIDTH-j)))
        sources = [views[d] for d in true]
        if record is not None:
            position = t if t < lead else lead+(t-lead) % other_period
            sources.append(sequence[position])
        elif air:
            sources.extend(external(w, t % len(w)) for w in air)
        spring = (wave ^ (FULL if mark else 0)).bit_length() if mark is not None else 0
        edge = 0
        if second and used < len(bits):
            previous = (history & 1) if t else int(x[0])
            edge = (wave ^ (FULL if previous else 0)).bit_length()
        first = max(spring, edge)
        loss = []
        for slot in links:
            i, j = slot
            bit = (sources[i] ^ views[j]).bit_length()
            if bit > first:
                first = bit
                loss = [slot]
            elif bit and bit == first:
                loss.append(slot)
        if first == 0:
            # All future contacts now agree. Find the earliest entry into
            # the final cycle by discarding the last incompatible past bit.
            delta = history ^ back
            wait = depth+1-(delta & -delta).bit_length() if delta else 0
            entry = max(t+wait, lead, int(second))
            ticks = entry+lcm(clock, other_period)
            for i, d in enumerate(true):
                check((i, d) in links, (i, d))
                links.remove((i, d))
            if not second:
                wrong = sum(1 << (i*(depth+1)+d) for i, d in links)
                return -wrong if wrong else cleared, p, held, ticks
            check(used == len(bits), used)
            if record is not None:
                check(all(i == 1 for i, _ in links), links)
                return tuple(j for _, j in links), ticks
            check(not links, links)
            # Construct the second board's recording from the beam history.
            u = (past+path)[depth-true[1]:]+x[q:]+x[:q]
            cut = max((i+1 for i in range(len(u)-n) if u[i] != u[i+n]), default=0)
            return (u[:cut], u[cut:cut+n]), ticks
        count = WIDTH-first+1
        recent = wave >> (first-1)
        a = recent & 1
        if second and record is None:
            path += format(recent, '0%db' % count)
        history = ((history << count) | recent) & roll
        q += (count-1)*speed
        t += count
        stop = False
        if loss:
            cleared = t
            for slot in loss:
                links.remove(slot)
            if rule in ('bend', 'bundle'):
                mark = a
            elif rule == 'now':
                stop = True
        elif first == spring:
            mark = None
            stop = True
        if first == edge and not stop:
            stop = bits[used] == '1'
            used += 1
        if stop:
            held += 1
        else:
            q += len(links) if rule == 'bundle' else 1
        q %= n
    raise RuntimeError('time limit')


def natural(x, depth):
    return ''.join(x[-j % len(x)] for j in range(depth, 0, -1))


def settings(group):
    independent = list(cams(1, 6))
    for x in cams(2, 7 if group == 'other' else 9):
        if group == 'twins':
            for pair in combinations_with_replacement(range(4), 2):
                yield (x, natural(x, 3), pair, phases(x)), '*'
        elif group == 'other':
            for d in range(4):
                for z in independent:
                    yield (x, natural(x, 3), (d,), (z,)), z
        else:
            for size in range(1, 5):
                for d in range(size+1):
                    z = phases(x)[-d % len(x)] if group == 'shadow' else ''
                    for mem in range(2**size):
                        yield (x, format(mem, '0%db' % size), (d,), (z,) if z else ()), z


def delay_audit():
    pieces = dict(bare=3, shadow=3, twins=1, other=3)
    pin = read('pinned')
    count = reduced = 0
    for group, files in pieces.items():
        actual = (row for i in range(1, files+1) for row in read('delay_'+group+str(i)))
        for args, y in settings(group):
            x, past, true, air = args
            fields = [x, past, ' '.join(map(str, true)), y]
            outputs = []
            for mode in ('plain', 'bend', 'now', 'bundle'):
                result, p, stops, _ = trial(*args, rule=mode)
                outputs.extend((result, p, stops))
                if mode == 'bend':
                    check(result > 0 and p == len(x) and stops > 0, (args, outputs))
            same(next(actual), fields+outputs)
            count += 1
            if group == 'shadow' and past == natural(x, len(past)):
                result, p, stops, _ = trial(*args, pin=True)
                same(next(pin), fields+[result, p, stops])
                check(result < 0 and stops == 0, (args, result))
                reduced += 1
        check(next(actual, None) is None, group)
    check(next(pin, None) is None and (count, reduced) == (356604, 13636), count)
    return count, reduced


if __name__ == '__main__':
    print(delay_audit())
