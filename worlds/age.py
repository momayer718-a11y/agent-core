"""Independent age-visible readers, plus conditional permutation controls."""
from collections import Counter
import itertools
import json
from math import comb
import os
from pathlib import Path
import random
import shutil
import sqlite3
import sys

from .blind import score
from .eye import validate
from .measure import audit, require
from .series import entries, seed


def frames(base):
    with sqlite3.connect((base/'private/events.db').as_uri()+'?mode=ro', uri=True) as db:
        for i in range(1,13):
            first, second = entries(i)[:2]
            old, new = (json.loads(db.execute('SELECT state FROM log WHERE lane=? ORDER BY rowid DESC',
                                               (lane,)).fetchone()[0]) for lane in (first,second))
            photo = [''.join('x' if x == 'o' and y == '.' else y for x,y in zip(a,b))
                     for a,b in zip(old['holes'],new['holes'])]
            order = list(range(24))
            random.Random(seed(i,'age order')).shuffle(order)
            name = f"t{seed(i,'age door'):016x}"[:7]
            yield i, name, [photo[j] for j in order], ''.join(new['colors'][j] for j in order)


def setup(base):
    audit(base)
    with sqlite3.connect((base/'private/pictures.sqlite').as_uri()+'?mode=rw', uri=True) as db:
        for _,lane,pic,_ in frames(base):
            db.execute('INSERT INTO frames VALUES(?,?,NULL)',(lane,json.dumps(pic)))
            shutil.copyfile(Path(__file__).with_name('eye.py'),base/'door'/lane)
    print(*sorted(p.name for p in (base/'door').glob('t*')))


def conditional(photo, truth, picks):
    """Distribution under uniform permutation within each final geometry."""
    validate(picks)
    geometry = [r.replace('x','.') for r in photo]
    chosen = [geometry[j-1] for j in picks]
    totals = Counter(geometry)
    taken = Counter(chosen)
    positives = Counter(g for g,c in zip(geometry,truth) if c == 'A')
    weights = Counter()
    for bits in itertools.product('AB',repeat=8):
        used = Counter(g for g,c in zip(chosen,bits) if c == 'A')
        weight = 1
        for g,n in taken.items():
            needed = positives[g]-used[g]
            if needed < 0 or needed > totals[g]-n:
                weight = 0
                break
            weight *= comb(totals[g]-n,needed)
        if weight:
            weights[score(bits)] += weight
    return weights


def report(base):
    actual = 0
    dist = {0:1}
    with sqlite3.connect((base/'private/pictures.sqlite').as_uri()+'?mode=ro', uri=True) as db:
        for i,lane,pic,truth in frames(base):
            rec,answer = db.execute('SELECT picture,answer FROM frames WHERE lane=?',(lane,)).fetchone()
            require(json.loads(rec) == pic and answer, lane)
            picks = json.loads(answer)
            point = score(''.join(truth[j-1] for j in picks))
            actual += point
            null = conditional(pic,truth,picks)
            print(i, point, 'conditional mean', sum(k*w for k,w in null.items())/null.total(),
                  [pic[j-1] for j in picks])
            new = Counter()
            for k,w in dist.items():
                for x,y in null.items():
                    new[k+x] += w*y
            dist = new
    print('hits',actual,'conditional mean',sum(k*w for k,w in dist.items())/dist.total(),
          'conditional upper tail', sum(w for k,w in dist.items() if k>=actual)/dist.total())


if __name__ == '__main__':
    os.umask(0o077)
    {'setup':setup,'report':report}[sys.argv[2]](Path(sys.argv[1]).resolve())
