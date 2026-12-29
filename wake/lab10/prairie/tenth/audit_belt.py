"""Independent calendar audit for stages four and five.

Append predictions to an absolute launch log. Scheduled positions never move.
No tags are simulated. Simultaneous comparisons in a no-growth interval use
a bitwise difference of the two strings. To test an infinite match, check
whether the waiting word commutes with the next source block.
"""
import csv
from pathlib import Path
from typing import NamedTuple


ROOT = Path(__file__).resolve().parent


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def period(w):
    return next(d for d in range(1, len(w)+1) if w[:d]*(len(w)//d) == w)


def inputs(maximum):
    for n in range(1, maximum+1):
        for i in range(2**n):
            w = format(i, '0%db' % n)
            for s in ('0', '1'):
                yield n, w, period(w), s


def mismatch(a, b):
    require(len(a) == len(b), (a, b))
    return (int(a, 2) ^ int(b, 2)).bit_count()


class Account(NamedTuple):
    stats: tuple
    order: str
    expansions: list
    extra: tuple


def compute(word, initial, treatment):
    n, p = len(word), period(word)
    # At most 128 launches can be booked ahead at any time.
    rain = word.encode('ascii')*(2+128//n)
    booked = bytearray(initial, 'ascii')
    hits = {}
    events = []
    t = ready = mistakes = last = 0
    over = -1
    cycle = cyclic_loss = 0
    clean = keep = turn = -1
    while True:
        i = t % n
        length = len(booked)-t
        if length > p and over == -1:
            over = t
        if t >= ready:
            a, b = booked[t:], rain[i:i+n]
            if a+b == b+a:
                status = 'fit'
                clean = last
                keep = mismatch(a, rain[i:i+length])
                turn = mismatch(a[1:]+a[:1], rain[i:i+length])
                break
        if length >= 128 or t >= 100000:
            status = 'size' if length >= 128 else 'ticks'
            break
        if treatment == 'flip':
            key = booked[t], i
            if key in hits:
                status = 'cycle'
                onset, old = hits[key]
                cycle = t-onset
                cyclic_loss = mistakes-old
                break
            hits[key] = t, mistakes
        if t < ready:
            # All launches until release have been scheduled already.
            span = min(ready, 100000)-t
            require(span <= length, (span, length))
            actual = rain[i:i+span]
            diff = int(booked[t:t+span], 2) ^ int(actual, 2)
            if diff:
                mistakes += diff.bit_count()
                last = t+span-((diff & -diff).bit_length()-1)
            booked.extend(actual)
            t += span
            continue
        x, y = booked[t], rain[i]
        if x != y:
            mistakes += 1
            last = t+1
        if (x == y or treatment in ('off', 'flip') or
                (treatment == 'prime' and t == 0)):
            booked.append(y)
        else:
            events.append(t)
            if treatment in ('swap', 'reverse'):
                booked.extend((y, x))
            else:
                copy = 48 if treatment == 'left' else 49 if treatment == 'right' else x
                booked.extend((copy, y))
            if treatment not in ('swap', 'copy'):
                ready = len(booked)-(2 if treatment == 'front' else 1)
        t += 1
    stats = (status, length, int(status == 'fit' and p == length), t, mistakes,
             clean, keep, turn)
    return Account(stats, booked[t:].decode('ascii'), events, (over, cycle, cyclic_loss))


def wait_string(events, treatment):
    encoded = ''
    release = 0
    for index, now in enumerate(events):
        require(0 <= now-release <= 15, events)
        encoded += '0123456789abcdef'[now-release]
        release = now+index+2-(treatment == 'front')
    return encoded


def date_string(result):
    return ' '.join(str(v) for v in result.expansions)


def raw_rows():
    for n, word, p, seed in inputs(10):
        for mode in ('copy', 'reverse', 'flip'):
            label = 'swap' if mode == 'reverse' else mode
            out = compute(word, seed, label)
            yield n, word, p, seed, mode, *out.stats[:6], *out.extra


def punch_rows(mode):
    for n, word, p, seed in inputs(12):
        trial = compute(word, seed, mode)
        yield n, word, p, seed, *trial.stats, wait_string(trial.expansions, mode)


def shifted_rows():
    for n, word, p, seed in inputs(9):
        if n != p or p == 1:
            continue
        out = compute(word, seed, 'rear')
        offset = 0
        for step in range(1, 5):
            require(out.stats[0] == 'fit', out)
            offset += out.stats[3]
            now = (word*2)[offset % p:offset % p+p]
            before = out.order
            past = now*(len(before)//p)
            still = mismatch(before, past)
            both = mismatch(before[1:]+before[:1], past[1:]+past[:1])
            offset += 1
            phase = (word*2)[offset % p:offset % p+p]
            fixed = compute(phase, before, 'off')
            out = compute(phase, before, 'rear')
            require(fixed.stats[0] == out.stats[0] == 'fit', out)
            yield (p, word, seed, step, len(before), phase, still, both, fixed.stats[1],
                   fixed.stats[3], fixed.stats[4], *out.stats, date_string(out))


def long_rows():
    for b in (4, 8, 12, 16, 24, 32, 48, 64):
        for start in range(2):
            w = ''.join(str((start ^ t ^ (t//b)) & 1) for t in range(2*b))
            for seed in '01':
                out = compute(w, seed, 'rear')
                yield b, start, seed, period(w), *out.stats, date_string(out)


def compare(name, results):
    total = 0
    with (ROOT/(name+'.csv')).open(encoding='ascii') as f:
        it = csv.reader(f)
        next(it)
        for row, expected in zip(it, results, strict=True):
            total += 1
            require(row == list(map(str, expected)), (name, total, row, expected))
    return total


def audit():
    counts = [compare('growth', raw_rows())]
    for mode in ('rear', 'front', 'reverse', 'left', 'right', 'prime'):
        counts.append(compare('punch_'+mode, punch_rows(mode)))
    counts.extend((compare('shifts', shifted_rows()), compare('long', long_rows())))
    require(counts == [12276]+[16380]*6+[7792, 32], counts)
    return counts


if __name__ == '__main__':
    print(audit())
