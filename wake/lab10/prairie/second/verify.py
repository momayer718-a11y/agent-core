"""Read only. Full replay plus separate checks on decoded records."""
import csv
from collections import Counter
from pathlib import Path
import run

if not __debug__:
    raise RuntimeError('Assertions required')


def read(name, count):
    with Path(__file__).with_name(name + '.csv').open() as f:
        rows = list(csv.reader(f))[1:]
    assert len(rows) == count
    return rows


def decode(code):
    assert len(code) == 8 and int(code[6:]) < 48
    g = [int(x) for x in code[:4]]
    s, b = map(int, code[4:6])
    assert max(g) < 8 and s < 4 and b < 2
    return g, s, b


def trace(code, size, advance=0):
    g, s, b = decode(code)
    digits = ''
    for _ in range(size + advance):
        s, use = divmod(g[s], 2)
        digits += str(use)
    return digits[advance:]


def classify(p):
    if p == '10001000':
        return 0
    if p == '11111111':
        return 1
    if p == '00000000':
        return 2
    return 3 if p.count('1') == 2 and p[:4] == p[4:] else 4


def main():
    for name, data in run.generate().items():
        assert Path(__file__).with_name(name).read_bytes() == data, name
    for _, _, _, *values in read('blocks', 768):
        z = list(map(int, values))
        for i in range(4):
            assert 0 <= z[i] <= z[4+i] <= 4096
            assert z[8+i] == 8*z[4+i] - 16384 - 2*z[i]
        assert 0 <= z[13] <= z[12] <= 2*z[13]
    rings, aligned = {}, {}
    for seed, arm, t, *values, cells in read('snapshots', 816):
        codes = cells.split()
        assert len(codes) == 64
        counts = Counter(classify(trace(c, 8)) for c in codes)
        assert [counts[i] for i in range(5)] == list(map(int, values))
        rings[seed, arm, int(t)] = codes
        aligned[seed, arm, int(t)] = counts[0]
    # Recount from age of last refresh, sharing only the water generator.
    scores = {}
    for seed, arm, field, mode, *values in read('tests', 384):
        water = dict(run.fields(int(seed)))[field]
        u = h = 0
        for code, n in Counter(rings[seed, arm, 4096]).items():
            if mode in ('always', 'never'):
                p = str(int(mode == 'always')) * 1024
            else:
                p = trace(code, 1024, int(mode == 'early'))
            u += n * p.count('1')
            last = -1
            for i, digit in enumerate(p):
                if digit == '1':
                    last = i
                value = water[last] if last >= 0 else int(code[5])
                if value == water[i]:
                    h += n
        gain = 4*(2*h-65536)-2*u
        assert [u, h, gain] == list(map(int, values))
        scores[seed, arm, field, mode] = gain
    for arm in run.ARMS:
        established = [str(s) for s in run.SEEDS
                       if min(aligned[str(s), arm, t] for t in (3584, 3840, 4096)) >= 32]
        patterns = Counter(trace(c, 8) for s in run.SEEDS for c in rings[str(s), arm, 4096])
        print(arm, established, patterns.most_common(7))
        for field in ('period', 'random'):
            for seed in established:
                print(seed, field, [scores[seed, arm, field, m] / 65536
                                   for m in ('native', 'early', 'always', 'never')])
    print('OK: 816 snapshots, 768 blocks, 384 tests')


if __name__ == '__main__':
    main()
