"""Offline simulation. 7 means never. Slots 0,1 from left, 2,3 from right."""
import itertools as it
import json


def play(copies, times, live, delays, lost):
    inbox = [set(), set()]
    done = 0
    cancelled = [False, False]
    for tick in range(1, 7):
        for side in (0, 1):
            if tick in inbox[side]:
                cancelled[side] = True
            if live & (1 << side) and times[side] == tick and not cancelled[side]:
                done |= 1 << side
                for offset in range(copies):
                    slot = 2 * side + offset
                    if slot != lost:
                        inbox[1-side].add(tick + offset + delays[slot])
    return str(done)


def rows():
    for n, a, b in it.product((1, 2), range(1, 8), range(1, 8)):
        result = ''.join(play(n, (a, b), live, delays, lost)
                         for live in (3, 1, 2)
                         for delays in it.product((1, 2, 3), repeat=4)
                         for lost in range(-1, 4))
        yield [n, a, b, result]


def frontier(records):
    yield 'copies,loss,symmetric,deadline,covered,safe,min_double'
    for n, loss, same, end in it.product((1, 2), (0, 1), (0, 1), range(1, 7)):
        scores = []
        for k, a, b, trace in records:
            if k != n or (same and a != b):
                continue
            worlds = trace if loss else trace[::5]
            if '0' not in worlds and max(a, b) <= end:
                scores.append(worlds.count('3'))
        yield f'{n},{loss},{same},{end},{len(scores)},{scores.count(0)},{min(scores)}'


if __name__ == '__main__':
    records = list(rows())
    with open('effects.jsonl', 'x') as out:
        for record in records:
            print(json.dumps(record), file=out)
    with open('frontier.csv', 'x') as out:
        print(*frontier(records), sep='\n', file=out)
