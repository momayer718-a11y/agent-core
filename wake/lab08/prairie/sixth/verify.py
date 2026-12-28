"""Recompute all published data in memory, then check independent predictions."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Run without -O')
from pathlib import Path
from collections import Counter
from xml.etree.ElementTree import fromstring
import audit
import carry
import figure
import probe
import replay

HERE = Path(__file__).resolve().parent


def compare(name, string):
    assert (HERE / name).read_bytes() == string.encode('utf-8'), name
    print('matched', name, flush=True)


def main():
    original = list(audit.rows())
    compare('audit.csv', audit.table(original))
    assert len(original) == 1536
    assert all(r['period'] and not r['drift'] and r['peak'] <= 1 for r in original)
    assert all(bool(r['per_hits']) == bool(r['first']) for r in original)
    for n, counts in zip((8, 10, 12), ((125, 176, 211, 210, 149),
                                      (119, 198, 195, 195, 148),
                                      (107, 191, 214, 214, 180))):
        batch = [r for r in original if r['n'] == n]
        gates = Counter(r['gate'] for r in batch)
        keep = [r for r in batch if r['gate'] == 'in']
        assert (gates['zero'], gates['early'], len(keep), sum(r['unequal'] for r in keep),
                sum(bool(r['first']) for r in keep)) == counts
    late = max((r for r in original if r['gate'] == 'in'), key=lambda r: r['first'])
    assert (late['seed'], late['cover'], late['first']) == (63459, 4, 274)
    frequent = next(r for r in original if r['seed'] == 63026)
    assert (frequent['period']*12, frequent['per_hits']) == (2652, 2130)
    assert max(r['rounds'] for r in original) == 2567
    normal = sum(2+3*max(r['n']*r['rounds'], r['cover']) for r in original)
    extra = sum(replay.last_item(r) for r in original)
    print('postponed item checked on all graphs', flush=True)

    cases = [carry.simulate(d) for d in range(2, 8)]
    compare('carry.csv', audit.table(cases))
    compare('formula.csv', audit.table(carry.forecast()))
    for row in cases:
        d = row['d']
        h = 2**(3*d-2)
        assert row['zero'] == 'LL' and row['pair'] == 'LR'
        assert row['first'] == row['predict'] == ((h-2)//d)*(3*d+1)
        assert not row['bad_rounds'] and row['min_visits'] == 2
    normal += sum(2+2*r['first'] for r in cases)
    svg = figure.draw()
    fromstring(svg)
    compare('witness.svg', svg)
    extra += 100

    hidden = list(probe.hidden(original))
    compare('hidden.csv', audit.table(hidden))
    assert Counter(r['shortest'] for r in hidden) == {0: 133, 1: 4, 2: 3, 3: 2}
    example = next(r for r in hidden if r['seed'] == 61149)
    assert example['mask'] == 100 and example['shortest'] == 3
    assert next(r for r in original if r['seed'] == 61149)['period'] == 7
    graph, initial, a, b, _ = audit.fixture(8, 61149)
    for entry, expected in ((a, 'RLLR'), (b, 'RLLL')):
        state = initial
        for v, symbol in zip((entry, 2, 5, 6), expected, strict=True):
            state, right = audit.send(graph, state, v)
            assert 'LR'[right] == symbol
        extra += 4
    counts, detail, shortest = probe.test_all()
    for name, rows in [('counts', counts), ('detail', detail), ('shortest', shortest)]:
        compare(name+'.csv', audit.table(rows))
    assert all(r['max_rises'] == 1 and not (r['falls'] or r['excess'] or r['jumps'])
               for r in counts)
    assert len(shortest) == 140 and all(r['shortest'] for r in shortest)
    assert len(detail) == 9352 and all(r['feedback'] for r in detail)
    assert Counter(r['errors'] for r in detail) == {0: 5402, 1: 3950}
    normal += 2*(len(detail)+sum(r['feedback'] for r in detail)+len(hidden)
                 +sum(r['tested']-1 for r in hidden+shortest)) + 384*(len(detail)+4)
    assert [r['hits'] for r in counts] == [14,14,13,25,40,21,19,41,27,23,48,29]
    assert [sum(r['feedback'] <= 128 for r in detail if r['d'] == d)
            for d in range(2, 6)] == [14, 126, 754, 555]
    extra += sum(replay.subsets(r) for r in hidden+shortest)
    review = replay.review(detail)
    compare('review.csv', audit.table(review))
    assert sum(r['shift_exceptions'] for r in review) == 3950
    assert sum(r['midpoints'] for r in review) == 86906
    assert [r['first_max'] for r in review] == [26, 78, 162, 288]
    assert sum(r['midpoint_exceptions'] for r in review) == 0
    extra += 2*sum(r['total'] for r in review)
    print('OK', normal, 'main items and', extra, 'additional items or batch equivalents')


if __name__ == '__main__':
    main()
