"""Run from this directory with python3.14 -B verify.py."""
from pathlib import Path
import belts


def expected(split, name):
    # Per-round counts derived by partitioning ordinary speeds.
    n = 64 if split else 8
    paths = n**3
    if name == 'retry':
        # Attempts require 0, 1 or 2 preceding successes.
        r = f = 7 * paths // 8
        bad = paths - paths // 8
    else:
        first = dict(stop=9, all=1, model12=6, model13=5, table12=4, table13=5)[name]
        hits = 9 - first
        good = hits * 4 if split else min(4, hits)
        loss = hits * 4 if split else hits - good
        r, f = 3*n*n*good, 3*n*n*loss
        bad = paths - (n-loss)**3
    return r, f, 3*paths//2-r, 3*paths-r-f, bad


def check():
    assert __debug__
    for v in range(1, 9):
        for d, t in zip((12, 13), belts.ordinary(v), strict=True):
            assert (t-1)*v < d <= t*v
        assert belts.dispatch(v, True) is (4*v >= 20)
        assert belts.dispatch(v, False) is None
    tables = belts.training()
    assert tables == [{2:{True},3:{True},4:{False},6:{False}},
                      {2:{True},3:{True},5:{False},7:{False}}]
    decide = {k: belts.policy(k, tables) for k in belts.RULES}
    def see(k, v, w):
        return next(belts.trace([(v,w)], decide[k]))
    assert see('stop',6,2) == see('stop',6,6) == ((2,3),False,None)
    assert see('all',6,2)[2] is False and see('all',6,6)[2] is True
    assert see('table12',4,4)[2] is False and see('table12',5,5)[2] is True
    assert see('model12',4,4)[2] is see('model12',5,5)[2] is None
    rows = []
    for split in (False, True):
        for name, rule in decide.items():
            got = belts.census(split, rule)
            assert got == expected(split, name), (split, name, got)
            row = '| ' + ' | '.join(map(str, ['双轴' if split else '同轴', name, *got])) + ' |'
            print(row, flush=True)
            rows.append(row)
    report = Path('REPORT.md').read_text(encoding='utf-8')
    assert rows == [s for s in report.splitlines() if s.startswith(('| 同轴', '| 双轴'))]
    print('OK')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check()
