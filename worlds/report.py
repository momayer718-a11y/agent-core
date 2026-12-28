"""Read-only measurement, independent of the simulator."""
import collections
import json
import sqlite3
import sys
from pathlib import Path


def report(root):
    con = sqlite3.connect((root / 'events.db').as_uri() + '?mode=ro', uri=True)
    for lane, in con.execute('SELECT DISTINCT lane FROM log'):
        rows = con.execute('SELECT action,state FROM log WHERE lane=? ORDER BY rowid', (lane,))
        initial = json.loads(next(rows)[1])
        mode = initial['mode']
        colors = initial['colors']
        seen = set()
        counts = collections.Counter()
        correct = score = 0
        holes = initial['holes']
        for action, state in rows:
            op, pos, val = json.loads(action)
            i = int(pos)-1
            hit = colors[i] == (mode if op == 'bite' else val)
            correct += hit
            score += 1 if hit else (-2 if op == 'bite' else -1)
            if i not in seen:
                counts[holes[i].count('.'), hit] += 1
                seen.add(i)
            if op == 'bite':
                j = int(val)-1
                assert holes[i][j] == 'o'
                holes[i][j] = '.'
            current = json.loads(state)
            assert current['holes'] == holes and current['score'] == score
        print(lane, 'hits', correct, 'score', score, 'first by gaps', dict(counts))


if __name__ == '__main__':
    report(Path(sys.argv[1]))
