"""Build read-only, anonymously numbered frames; score sealed choices."""
import collections
import itertools
import json
import math
import os
from pathlib import Path
import random
import shutil
import sqlite3
import sys

from .eye import validate
from .series import entries, seed


def frames(base):
    with sqlite3.connect((base/'private/events.db').as_uri()+'?mode=ro',uri=True) as db:
        for i in range(1,13):
            for stage,parent in enumerate(entries(i)[:2]):
                lane = f"p{seed(i,'photo'+str(stage)):016x}"[:7]
                order = list(range(24))
                random.Random(seed(i,'rename'+str(stage))).shuffle(order)
                s = json.loads(db.execute('SELECT state FROM log WHERE lane=? ORDER BY rowid DESC',
                                          (parent,)).fetchone()[0])
                picture = [''.join(s['holes'][j]) for j in order]
                truth = ''.join(s['colors'][j] for j in order)
                yield i,stage,lane,picture,truth


def setup(base):
    if any((base/'door').iterdir()):
        raise ValueError('retire entrances first')
    with sqlite3.connect(base/'private/pictures.sqlite') as db:
        db.execute('CREATE TABLE frames(lane TEXT PRIMARY KEY,picture TEXT,answer TEXT)')
        for _,_,lane,pic,_ in frames(base):
            db.execute('INSERT INTO frames VALUES(?,?,NULL)',(lane,json.dumps(pic)))
            shutil.copyfile(Path(__file__).with_name('eye.py'),base/'door'/lane)
    print(*sorted(p.name for p in (base/'door').iterdir()))


def score(eight):
    return sum((eight[j] == eight[j+1]) == (j < 4) for j in range(0,8,2))


def null(n):
    one = collections.Counter()
    for bits in itertools.product('AB', repeat=8):
        one[score(bits)] += math.comb(16,12-bits.count('A'))
    weights = {0:1}
    for _ in range(n):
        result = collections.Counter()
        for j,count in weights.items():
            for k,weight in one.items():
                result[j+k] += count*weight
        weights = result
    return weights


def results(base):
    with sqlite3.connect((base/'private/pictures.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        for i,stage,lane,pic,truth in frames(base):
            actual,answer = db.execute('SELECT picture,answer FROM frames WHERE lane=?',(lane,)).fetchone()
            if json.loads(actual) != pic or not answer:
                raise ValueError(lane)
            picks = json.loads(answer)
            validate(picks)
            labels = ''.join(truth[j-1] for j in picks)
            gaps = ''.join(str(pic[j-1].count('.')) for j in picks)
            yield i,stage,score(labels),gaps,labels


def report(base):
    totals = [0,0]
    for i,t,s,g,l in results(base):
        print(i,t,s,g,l)
        totals[t] += s
    weights = null(12)
    for total in totals:
        p = sum(w for k,w in weights.items() if k>=total)/sum(weights.values())
        print(total, '/48, upper null tail', p)


if __name__ == '__main__':
    os.umask(0o077)
    {'setup':setup,'report':report}[sys.argv[2]](Path(sys.argv[1]).resolve())
