"""Rebuild the full dry-start screen. Python 3.14 and a C++17 compiler."""
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from world import ROOT, masks, read, table
from source import COLUMNS

NEW = range(360000, 376384)
LIVES = (16, 20, 24, 28, 32)
STATS = 'life seed eligible kept active strong every unknown rings'


def screen(binary, seeds, lives):
    board_counts, reps = [], []
    for life in lives:
        data = ''.join(f'{s} {a} {b} {life}\n' for s in seeds for a, b in [masks(s)])
        output = subprocess.check_output([binary], input=data, text=True)
        counter, number, count = Counter(), 0, 0
        for row in output.splitlines():
            kind, *fields = row.split()
            length, seed, *x = map(int, fields)
            assert length == life
            if kind == 'S':
                assert seed == seeds[count] and len(x) == 7
                count += 1
                counter.update(dict(zip(STATS.split()[2:], x)))
                board_counts.append((life, seed, *x))
            else:
                assert kind == 'C' and seed == seeds[count-1]
                number += 1
                reps.append((life, number, seed, *x))
        assert count == len(seeds) and number == counter['rings']
        assert sum(v[4] for v in reps if v[0] == life) == counter['every']
        print(life, len(seeds), dict(counter), flush=True)
    return board_counts, reps


def calibrate(binary):
    if not (ROOT/'../eighth/twins.csv').exists():
        return
    tally = defaultdict(Counter)
    for r in read('../eighth/twins.csv'):
        tally[int(r['life']), int(r['seed'])].update(
            {k: int(r[k]) for k in 'eligible kept uses strong every unknown'.split()})
    stats, reps = screen(binary, range(350000, 354096), (16, 20))
    for life, seed, *x in stats:
        assert x[:-1] == [tally[life, seed][k] for k in 'eligible kept uses strong every unknown'.split()]
    expected = [tuple(map(int, r.values())) for r in read('source.csv')]
    assert [z[:1]+z[2:] for z in reps] == [z[:1]+z[2:] for z in expected]
    print('Previous two cohorts and all representatives agree.', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/'screen'
        subprocess.run(['c++', '-O3', '-std=c++17', str(ROOT/'screen.cpp'), '-o', exe], check=True)
        calibrate(exe)
        counts, reps = screen(exe, NEW, LIVES)
        table('grid.csv', STATS, counts)
        table('scan.csv', COLUMNS, reps)
