"""Independent, read-only reconstruction. No imports from the action engine."""
from collections import Counter
from dataclasses import dataclass
import json
from math import comb, log2
from pathlib import Path
import random
import sqlite3
from statistics import mean
import sys

from .series import entries, seed


@dataclass(frozen=True)
class Board:
    colors: str
    gaps: tuple[int, ...]

    def counts(self):
        return Counter(zip(self.gaps, self.colors))

    def shuffle(self, rng):
        g = list(self.gaps)
        rng.shuffle(g)
        return Board(self.colors, tuple(g))


@dataclass(frozen=True)
class Life:
    start: Board
    end: Board
    score: int
    visited: tuple[int, ...]
    moves: int


def require(test, detail):
    if not test:
        raise ValueError(detail)


def reconstruct(db, lane, initial, parent, mode, budget, key):
    records = db.execute("SELECT action,state FROM log WHERE lane=? ORDER BY rowid", (lane,))
    colors, rows = initial
    rows = rows.copy()
    before = Board(colors, tuple(row.count('.') for row in rows))
    visits = {}
    points = 0
    moves = -1
    for moves, (action, state) in enumerate(records):
        act = json.loads(action)
        if moves == 0:
            require(act == ['start', parent, mode, str(budget), str(key)], (lane, 'start'))
        else:
            op, r, t = act
            row, tooth = int(r)-1, int(t)-1
            require(op == 'bite' and 0 <= row < 24 and 0 <= tooth < 4, (lane, 'action'))
            require(rows[row][tooth] == 'o' and moves <= budget, (lane, moves))
            visits[row] = True
            rows[row] = rows[row][:tooth] + '.' + rows[row][tooth+1:]
            points += 1 if colors[row] == mode else -2
        expected = dict(colors=list(colors), holes=list(map(list, rows)), mode=mode,
                        left=budget-moves, score=points, calls={})
        require(json.loads(state) == expected, (lane, 'snapshot', moves))
    require(moves > 0, (lane, 'no moves'))
    after = Board(colors, tuple(row.count('.') for row in rows))
    return Life(before, after, points, tuple(visits), moves), rows


def audit(base):
    path = base / 'private/events.db'
    lives = []
    with sqlite3.connect(path.as_uri()+'?mode=ro', uri=True) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity')
        require(db.execute('SELECT count(DISTINCT lane) FROM log').fetchone()[0] == 36, 'count')
        for i in range(1,13):
            a,b,c = entries(i)
            key = seed(i, 'map')
            colors = list('AB'*12)
            random.Random(key).shuffle(colors)
            colors = ''.join(colors)
            first, rows = reconstruct(db, a, (colors,['oooo']*24), '-', 'A', 20, key)
            real, _ = reconstruct(db, b, (colors,rows), a, 'B', 12, 0)
            shift = seed(i,'shuffle')
            random.Random(shift).shuffle(rows)
            fake, _ = reconstruct(db, c, (colors,rows), a, 'B', 12, shift)
            lives.append((first, real, fake))
    return lives


def decode(boards):
    """Leave-one-world-out decoder of individual labels using only gap count."""
    parts = [b.counts() for b in boards]
    totals = sum(parts, Counter())
    hits = 0
    for test in parts:
        train = totals - test
        for (g, label), n in test.items():
            margin = train[g, label] - train[g, 'AB'.replace(label,'')]
            hits += n * (1 if margin > 0 else 0.5 if margin == 0 else 0)
    n = totals.total()
    bits = sum(v / n * log2(2*v/(totals[g,'A']+totals[g,'B']))
               for (g, _), v in totals.items())
    return hits/n, bits, [(totals[g,'A'], totals[g,'B']) for g in range(5)]


def report(lives):
    print('world A B shuffled delta | distinct rows probed, B hits by gap')
    diffs = []
    for i, (a,b,c) in enumerate(lives,1):
        diffs.append(b.score-c.score)
        print(i, a.score, b.score, c.score, diffs[-1],
              *(dict(Counter((r.start.gaps[j],r.start.colors[j]) for j in r.visited)) for r in (b,c)))
    print('moves',sum(r.moves for trio in lives for r in trio))
    wins = sum(d>0 for d in diffs)
    n = sum(d!=0 for d in diffs)
    tail = sum(comb(n,k) for k in range(min(wins,n-wins)+1)) / 2**n
    print('W/T/L', wins,len(lives)-n,n-wins,'mean difference',mean(diffs),
          'two-sided sign test', min(1,2*tail))
    for group in list(zip(*lives))[1:]:
        print('mean',mean(r.score for r in group),
              'first bite',Counter((r.start.gaps[r.visited[0]],r.start.colors[r.visited[0]]) for r in group),
              'distinct',Counter((r.start.gaps[j],r.start.colors[j]) for r in group for j in r.visited),
              'remaining teeth',sum(96-sum(r.end.gaps) for r in group))
        for when in ('start','end'):
            boards = [getattr(r,when) for r in group]
            print(when,'accuracy, plug-in bits, counts A/B:',decode(boards),
                  'partial',sum(0<g<4 for board in boards for g in board.gaps))


if __name__ == '__main__':
    report(audit(Path(sys.argv[1]).resolve()))
