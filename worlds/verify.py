"""Read-only final review. Run against a fully retired series, never a live turn."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys

from . import age, blind, kin
from .measure import audit, require


def check(base):
    lives = audit(base)
    kin.report(base)
    for folder in (base, base/'kin'):
        require(not any((folder/'door').iterdir()), 'active entrance')
    answers = {}
    for name, table in [('pictures.sqlite','frames'), ('kin/private/events.db','log')]:
        source = (base/'private'/name if name == 'pictures.sqlite' else base/name)
        with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as db:
            require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],name)
            if table == 'frames':
                answers = {lane:json.loads(ans) for lane,ans in db.execute('SELECT lane,answer FROM frames')}
                require(len(answers)==36,'picture count')
            else:
                nkin = sum(json.loads(a)[0]=='bite' for a, in db.execute(
                    "SELECT action FROM log WHERE lane LIKE 'k%'"))
    plain = {(i,t):s for i,t,s,_,_ in blind.results(base)}
    for i,t,lane,pic,truth in blind.frames(base):
        board = lives[i-1][t].end
        require(Counter((r.count('.'),c) for r,c in zip(pic,truth)) == board.counts(),lane)
    print('map | A | B | shuffled | pair scores: early late age')
    totals = [0]*3
    for i,lane,pic,truth in age.frames(base):
        first, real, fake = lives[i-1]
        trace = Counter(zip(first.end.gaps,real.end.gaps,real.end.colors))
        recovered = Counter((row.count('.'),4-row.count('o'),c) for row,c in zip(pic,truth))
        require(trace==recovered, (i,'age split'))
        picks = answers[lane]
        # Recalculate the relationship decisions without the scoring function.
        hits = sum(truth[x-1]==truth[y-1] for x,y in [picks[:2],picks[2:4]])
        hits += sum(truth[x-1]!=truth[y-1] for x,y in [picks[4:6],picks[6:]])
        scores = [plain[i,0],plain[i,1],hits]
        totals = [a+b for a,b in zip(totals,scores)]
        print(i,first.score,real.score,fake.score,*scores)
    print('total pair hits',totals,'main bites',sum(l.moves for group in lives for l in group),
          'kin bites',nkin,'sealed answers',len(answers))
    blind.report(base)
    age.report(base)


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve())
