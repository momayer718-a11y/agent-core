"""Same physical starting snapshots and budgets as B. New entrants prefer A."""
from collections import Counter
import os
from pathlib import Path
import shutil
import sqlite3
from statistics import mean
import subprocess
import sys

from .measure import audit, reconstruct, require
from .replay import feed, masked
from .series import entries, seed


def names(i):
    return entries(i)[0], f"k{seed(i,'kin'):016x}"[:8]


def setup(base):
    lives = audit(base)
    folder = base/'kin'
    folder.mkdir(mode=0o700)
    (folder/'private').mkdir()
    (folder/'door').mkdir()
    script = base/'private/teeth.py'
    require(script.read_bytes() == Path(__file__).with_name('teeth.py').read_bytes(),
            'check engine revision before use')
    with sqlite3.connect((base/'private/events.db').as_uri()+'?mode=ro',uri=True) as db:
        with sqlite3.connect(folder/'private/events.db') as fork:
            fork.execute('CREATE TABLE log (lane, action, state)')
            for i in range(1,len(lives)+1):
                parent,_ = names(i)
                fork.execute('INSERT INTO log VALUES(?,?,?)',db.execute(
                    'SELECT * FROM log WHERE lane=? ORDER BY rowid DESC',(parent,)).fetchone())
    for i in range(1,len(lives)+1):
        parent, lane = names(i)
        subprocess.run([sys.executable,'-B',script,folder/'private',lane,'start',
                        parent,'A','12','0'],check=True)
        shutil.copyfile(script,folder/'door'/lane)
        print(i,lane)


def report(base):
    import json
    lives = audit(base)
    results = []
    transitions = Counter()
    with sqlite3.connect((base/'kin/private/events.db').as_uri()+'?mode=ro',uri=True) as db:
        with sqlite3.connect((base/'private/events.db').as_uri()+'?mode=ro',uri=True) as original:
            for i,(a,_,_) in enumerate(lives,1):
                parent,lane = names(i)
                rec = original.execute('SELECT state FROM log WHERE lane=? ORDER BY rowid DESC',
                                       (parent,)).fetchone()[0]
                initial = (a.end.colors,[''.join(row) for row in json.loads(rec)['holes']])
                actor,_ = reconstruct(db,lane,initial,parent,'A',12,0)
                require(actor.start==a.end,lane)
                pattern = [(a.end.gaps[j],a.end.colors[j]) for j in actor.visited]
                if 1 in a.end.gaps:
                    transitions[tuple(pattern[:2])] += 1
                fixed = feed(a.end,'A',12,True)[1]
                results.append((actor.score,fixed,1-masked(a.end)))
                print(i,actor.score,fixed,pattern)
    print('mean actual, fixed, A share',*map(mean,zip(*results)))
    print('first two distinct on maps with singles',transitions)


if __name__=='__main__':
    os.umask(0o077)
    {'setup':setup,'report':report}[sys.argv[2]](Path(sys.argv[1]).resolve())
