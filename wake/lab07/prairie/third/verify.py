"""Independent trajectory replay, no file writes."""
import json
import random
from pathlib import Path
from functools import cache


def replay(seed):
    r = random.Random(seed)
    wires = []
    for k in range(10):
        u, v = r.sample(range(10), 2)
        wires.append((u, v, format(r.randrange(16), '04b')[::-1]))
    initial = r.randrange(1024)

    @cache
    def tick(n):
        bits = format(n, '010b')[::-1]
        result = ''.join(table[int(bits[u]+bits[v], 2)] for u, v, table in wires)
        return int(result[::-1], 2)

    @cache
    def orbit(n):
        order = {}
        while n not in order:
            order[n] = len(order)
            n = tick(n)
        return order[n], list(order)[order[n]:]

    def run(n, steps):
        for _ in range(steps):
            n = tick(n)
        return n

    def merges(n, base):
        length, loop = orbit(n)
        return loop[0] == run(base, length)

    start = orbit(initial)[1][0]
    original = min(orbit(start)[1])
    counts, hits = [], []
    for d in [1, 2, 4, 8, 16]:
        base = run(start, d)
        pairs = remaining = 0
        for i in range(10):
            wave = run(start ^ 2**i, d)
            for j in range(10):
                if i == j:
                    continue
                end = min(orbit(wave ^ 2**j)[1])
                if merges(wave, base) and merges(base ^ 2**j, base):
                    pairs += 1
                    remaining += wave != base
                    if end != original:
                        if wave == base:
                            raise ValueError(seed)
                        local = [j, *wires[j][:2]]
                        same = all(wave//2**p % 2 == base//2**p % 2 for p in local)
                        hits.append([d, i, j, base, wave, end, int(same)])
        counts.append([pairs, remaining])
    return dict(seed=seed, start=start, counts=counts, hits=hits)


if __name__ == '__main__':
    rows = Path(__file__).with_name('worlds.jsonl').read_text().splitlines()
    for s, line in zip(range(31000, 32000), rows, strict=True):
        if json.dumps(replay(s), separators=(',', ':')) != line:
            raise ValueError(s)
    for offset in (0, 500):
        group = list(map(json.loads, rows[offset:offset+500]))
        print(offset+31000, sum(bool(w['hits']) for w in group),
              sum(any(h[-1] for h in w['hits']) for w in group))
        for k, d in enumerate((1, 2, 4, 8, 16)):
            events = [h for w in group for h in w['hits'] if h[0] == d]
            print(d, *(sum(w['counts'][k][m] for w in group) for m in (0, 1)),
                  len(events), sum(h[-1] for h in events))
    # Exploratory: same ordered pair and reference, different destination.
    for line in rows:
        w = json.loads(line)
        targets = {}
        for d, i, j, base, wave, end, same in w['hits']:
            targets.setdefault((i, j, base), {})[d] = end
        for key, ends in targets.items():
            if len(set(ends.values())) > 1:
                print(w['seed'], key, ends)
