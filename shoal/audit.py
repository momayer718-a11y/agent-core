"""Read-only reconstruction of presented pictures, acceptance and ancestry."""
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import sys

from .host import design, make, tag, truth


def check(ok, context):
    if not ok:
        raise ValueError(context)


@dataclass
class Life:
    key: tuple
    arm: str
    view: dict
    pick: int
    answer: dict
    body_parent: tuple | None
    route_parent: tuple | None
    origins: list
    roads: dict
    hits: int
    fuel: int

    @property
    def points(self):
        return 2*self.hits-24+6*self.fuel-18

    @property
    def item(self):
        return self.view['items'][self.pick-1] if self.pick else None


def read_one(db,lives,i,t,k):
    key = (i,t,k)
    lane = tag(*key)
    record = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
    check(record and record[2],(lane,'missing'))
    last = [lives[i,t-1,j].answer for j in range(4)] if t else []
    view,sources = make(i,t,k,last)
    check(json.loads(record[0])==view,(lane,'picture'))
    acts = [json.loads(r[0]) for r in db.execute(
        'SELECT action FROM moves WHERE lane=? ORDER BY rowid',(lane,))]
    check(len(acts)==1+int(bool(sources)),(lane,'action count'))
    picked = record[1]
    if sources:
        check(acts[0][0]=='take' and int(acts[0][1])==picked and 0<=picked<=4,lane)
    else:
        check(picked==0,lane)
    bp = rp = None
    if picked:
        a,b = sources[picked-1]
        bp,rp = (i,t-1,a),(i,t-1,b)
    result = json.loads(record[2])
    act = acts[-1]
    check(act[0]=='sail' and len(act)==11 and all(len(x)==6 for x in act[1:5]),lane)
    codes = ''.join(act[1:5]).upper()
    check(result['codes']==codes and len(result['body'])==24,lane)
    origins,roads = [],{}
    for j,c in enumerate(codes):
        if c=='M':
            check(bp and view['items'][picked-1]['body'][j]!='?',(lane,j))
            value = lives[bp].answer['body'][j]
            origins.append(lives[bp].origins[j])
        else:
            value = view['radar'][j] if c=='R' else c
            origins.append(key)
        check(value in ('A','B') and value==result['body'][j],(lane,j))
    inherited = []
    for s in act[5:]:
        use = s[0].lower()=='m'
        j = int(s[1:] if use else s)
        check(1<=j<=24 and j not in roads,lane)
        if use:
            check(rp and j in lives[rp].roads,(lane,j))
            inherited.append(j)
        roads[j] = lives[rp].roads[j] if use else key
    check(list(roads)==result['route'] and inherited==result['copied'],lane)
    arm,q,want = design(i,t,k)
    sky = truth(i)
    check(view['radar'].count('?')==12 and sum(x==y for x,y in zip(view['radar'],sky))==q,key)
    hits = sum(x==y for x,y in zip(sky,result['body']))
    fuel = sum(sky[j-1]==want for j in roads)
    return Life(key,arm,view,picked,result,bp,rp,origins,roads,hits,fuel)


def audit(root,rounds=6):
    lives = {}
    with sqlite3.connect((root/'private/actions.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database')
        for t in range(rounds):
            for i in range(4):
                for k in range(4):
                    lives[i,t,k] = read_one(db,lives,i,t,k)
        if rounds==6:
            check(db.execute('SELECT count(*) FROM plays').fetchone()==(96,),'entrants')
            check(db.execute('SELECT count(*) FROM moves').fetchone()==(156,),'actions')
    return lives


if __name__=='__main__':
    for x in audit(Path(sys.argv[1]).resolve(),int(sys.argv[2])).values():
        print(*x.key,x.arm,x.hits,x.fuel,x.points,x.pick,x.answer['codes'].count('M'),len(x.answer['copied']))
