"""Run from this folder with python3.14 -B channels.py short|long [--save]."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import sys
import json


def run(seed, writable, block):
    b = seed % 4
    g = [b + 1 + seed // 4 % 4, b]
    theta = (F(1, 3), F(2, 5), F(1, 2), F(3, 5))[seed // 16 % 4]
    n = 4 if seed < 64 else 7
    rows = []
    for t in range(n + 4):
        active = g.copy()
        if block and 1 <= t <= n:
            active[0] = 0
        q = [F(x, 1 + sum(active)) for x in active]
        assert sum(q) + F(1, 1 + sum(active)) == 1
        rows.append(g + list(map(str, q)))
        if writable:
            g = [min(8, x + int(flow >= theta)) for x, flow in zip(g, q)]
    return rows, g


def score(real, sham):
    q, s = [[(F(a), F(b)) for _, _, a, b in rows] for rows in (real, sham)]
    base, hit, end = [sum(q[i]) for i in (0, 1, -4)]
    return [q[1][1] > q[0][1], hit < base and end >= base * F(9, 10) and end > hit,
            all(b > a for a, b in q[-3:]) and all(b <= a for a, b in s[-3:])]


def batch(name):
    start = dict(short=0, long=64)[name]
    lines = []
    for w in (False, True):
        counts = Counter()
        hits = []
        for seed in range(start, start + 64):
            (r, rg), (s, sg) = [run(seed, w, block) for block in (True, False)]
            flags = score(r, s)
            from check import audit
            audit(seed, w, r, s, rg, sg, flags)
            if all(flags):
                hits.append(seed)
            counts.update(k for k, v in zip('PRS', flags) if v)
            counts['zero_hit'] += r[1][3] == '0'
            counts['still'] += rg == r[0][:2]
            counts['sham_still'] += sg == s[0][:2]
            lines.append(json.dumps(dict(seed=seed, writable=w, blocked=r, sham=s,
                                         final=[rg, sg], PRS=flags), separators=(',', ':')))
        print(name, w, counts, len(hits), hits)
    assert len(lines) == 128
    data = ('\n'.join(lines) + '\n').encode()
    file = Path(name + '.jsonl')
    if sys.argv[2:] == ['--save']:
        with file.open('xb') as out:
            out.write(data)
    assert file.read_bytes() == data


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    batch(sys.argv[1])
