"""Read-only replay and independent event-order check."""
import json
from pathlib import Path
import bench


def direct(n, a, b, index):
    state, code = divmod(index, 405)
    if state == 1:
        return '1' if a < 7 else '0'
    if state == 2:
        return '2' if b < 7 else '0'
    if a == b:
        return '0' if a == 7 else '3'
    first, later = sorted((a, b))
    side = 0 if a < b else 2
    tape, loss = divmod(code, 5)
    arrivals = [first + (slot-side) + 1 + tape // 3**(3-slot) % 3
                for slot in range(side, side+n) if slot+1 != loss]
    if later <= 6 and later < min(arrivals, default=99):
        return '3'
    return '1' if a < b else '2'


def check():
    root = Path(__file__).resolve().parent
    rows = list(map(json.loads, (root/'effects.jsonl').read_text().splitlines()))
    assert len(rows) == 98 and rows == list(bench.rows())
    assert {(n,a,b) for n,a,b,_ in rows} == {
        (n,a,b) for n in (1,2) for a in range(1,8) for b in range(1,8)}
    for n,a,b,s in rows:
        assert len(s) == 1215
        for i, bit in enumerate(s):
            assert bit == direct(n,a,b,i), (n,a,b,i)
    lines = (root/'frontier.csv').read_text().splitlines()
    assert lines == list(bench.frontier(rows)) and len(lines) == 49
    keys = set()
    for line in lines[1:]:
        n,loss,same,d,total,safe,minimum = map(int,line.split(','))
        keys.add((n,loss,same,d))
        # Unused delays multiply counts. For gap g, late first/second
        # have respectively u,v possible delays among three.
        def doubles(g):
            u, v = max(0,3-g), min(3,max(0,4-g))
            if n == 1:
                return 81+4*u*27 if loss else u*27
            return 9*(3*u*v+3*v+3*u) if loss else 9*u*v
        gaps = [abs(i-j) for i in range(d) for j in range(d) if not same or i == j]
        assert (total,safe,minimum) == (len(gaps),sum(doubles(g)==0 for g in gaps),
                                        min(map(doubles,gaps))), line
    assert len(keys) == 48
    print('OK: 119070 worlds, 48 frontier rows')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without optimization')
    check()
