"""The separate 28-tick cohort uses new boards and only missed deposits."""
import subprocess
import tempfile
from pathlib import Path
from world import ROOT, table
from source import COLUMNS
from scan import screen, STATS
from replay import FIELDS, faults, observe, summarize
from fresh import circles, MARKS, test_mark

SEEDS = range(780000, 845536)


def screen_holdout():
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/'screen'
        subprocess.run(['c++', '-O3', '-std=c++17', str(ROOT/'screen.cpp'), '-o', exe], check=True)
        counts, reps = screen(exe, SEEDS, (28,))
        table('screening.csv', STATS, counts)
        table('board.csv', COLUMNS, reps)


def interventions():
    events, checks = [], []
    for key, b, ring, h, l in circles('board.csv'):
        for kind, i in faults(b, key[0], key[-1], ring):
            if kind != 'paint':
                continue
            rec = observe(key, b, ring, kind, i)
            events.append(rec)
            if rec[-1]:
                checks.extend(test_mark(key, b, ring, h, l, i, rec[10]))
    table('test.csv', FIELDS, events)
    table('pulse.csv', MARKS, checks)
    summarize(events)
    print('Individual tests, dormant marks:', len(checks), sum(r[-1] for r in checks))


if __name__ == '__main__':
    screen_holdout()
    interventions()
