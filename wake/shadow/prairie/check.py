"""Independent integer reconstruction using accumulated threshold crossings."""
from math import gcd


def ratio(x, den):
    d = gcd(x, den)
    return str(x // d) if d == den else f'{x // d}/{den // d}'


def audit(seed, w, r, s, rg, sg, flags):
    long, level, gap, low = int(seed >= 64), seed >> 4 & 3, seed >> 2 & 3, seed & 3
    high = low + gap + 1
    num, den = [(1, 3), (2, 5), (1, 2), (3, 5)][level]
    n = [4, 7][long]
    histories = []
    for rows, final, mask in [(r, rg, [1]+[0]*n+[1]*3), (s, sg, [1]*(n+4))]:
        assert len(rows) == len(mask)
        ca = cb = 0
        history = []
        for gate, row in zip(mask, rows):
            a, b = min(high + ca, 8), min(low + cb, 8)
            x = a * gate
            scale = 1 + b + x
            assert row == [a, b, ratio(x, scale), ratio(b, scale)]
            history.append((x, b))
            ca += w and den*x >= num*scale
            cb += w and den*b >= num*scale
        assert final == [min(high+ca, 8), min(low+cb, 8)]
        histories.append(history)
    real, sham = histories
    assert r[0] == s[0] and r[1][:2] == s[1][:2]
    assert all(a >= b for a, b in sham)
    first, last, base = real[1][1], real[n][1], high+low
    assert first < base
    expected = [low > 0, last > first and 10*last*(1+base) >= 9*base*(1+last),
                min(b-a for a, b in real[n+1:]) > 0]
    assert expected == flags
    if not w or not low:
        assert not any(flags[1:])
