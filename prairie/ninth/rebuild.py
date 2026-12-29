"""Compare a second derivation of both cohorts, including every dry-start weight."""
import subprocess as sp
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from random import Random
from audit import D, rows


def check(exe, board, group, seeds, lives):
    expected = defaultdict(list)
    for r in rows(group):
        expected[r['life'], r['seed']].append(
            tuple(r[k] for k in ('heavy','light','hit','target','period','count')))
    stats = iter(rows(board))
    for life in lives:
        lines = []
        for seed in seeds:
            rng = Random(seed)
            a = rng.getrandbits(36)
            rng.randrange(144)
            b = rng.getrandbits(36)
            lines.append(f'{seed} {a} {b} {life}\n')
        result = iter(sp.check_output([exe],input=''.join(lines),text=True).splitlines())
        n = 0
        for seed in seeds:
            counts = tuple(map(int, next(result).split()))
            assert counts == tuple(next(stats).values()) and counts[:2] == (life,seed)
            for item in expected.pop((life,seed),[]):
                assert item == tuple(map(int,next(result).split())), (life,seed,item)
            n += counts[-1]
        assert next(result,None) is None
        print(life,len(seeds),'boards',n,'distinct cycles with matching counts and representatives', flush=True)
    assert not expected and next(stats,None) is None


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/'rebuild'
        sp.run(['c++','-O3','-std=c++17',str(D/'rebuild.cpp'),'-o',exe],check=True)
        check(exe,'grid.csv','scan.csv',range(360000,376384),(16,20,24,28,32))
        check(exe,'screening.csv','board.csv',range(780000,845536),(28,))
