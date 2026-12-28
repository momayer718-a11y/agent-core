"""Aggregate view of entrants in sealed and still-open cohorts."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys

from .host import MODELS, design, tag, truth


def summary(root,t):
    db = sqlite3.connect((root/'private/actions.sqlite').as_uri()+'?mode=ro',uri=True)
    status = Counter()
    for i in range(4):
        for k in range(4):
            lane = tag(i,t,k)
            row = db.execute('SELECT picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
            if row is None:
                continue
            pick,raw = row
            if raw:
                status['done'] += 1
                a = json.loads(raw)
                status['bits'] += a['codes'].count('M')
                status['routes'] += len(a['copied'])
                status['hits'] += sum(x==y for x,y in zip(a['body'],truth(i)))
                status['took'] += bool(pick)
            else:
                print(i,MODELS[k],lane, design(i,t,k)[0],pick if pick else '-')
    print(status)


if __name__=='__main__':
    summary(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
