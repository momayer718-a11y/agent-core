"""Fresh readers on paired screens. Separate state, no return to the main line."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from statistics import mean
import json
import os
import shutil
import sqlite3
import sys

from .audit import audit, check
from .gate import parse
from .host import MODELS,tag,truth
from .measure import attraction


def rotated(v):
    result = deepcopy(v)
    result['items'] = result['items'][2:]+result['items'][:2]
    return result


def lane(x):
    return 'q'+tag(*x.key)[1:]


def prepare(root,lives):
    folder = root/'order'
    folder.mkdir(mode=0o700,exist_ok=True)
    (folder/'private').mkdir(exist_ok=True)
    (folder/'gate').mkdir(exist_ok=True)
    with sqlite3.connect(folder/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE IF NOT EXISTS plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS moves(lane TEXT,action TEXT)')
        for x in lives.values():
            if x.arm!='whole':
                continue
            if db.execute('SELECT 1 FROM plays WHERE lane=?',(lane(x),)).fetchone():
                continue
            db.execute('INSERT INTO plays VALUES(?,?,NULL,NULL)',(lane(x),json.dumps(rotated(x.view))))
            shutil.copyfile(Path(__file__).with_name('gate.py'),folder/'gate'/lane(x))
            print(*x.key,MODELS[x.key[2]],lane(x))


def best_weight(col,idx):
    return (col[idx]==max(col))/col.count(max(col))


def results(root,lives):
    db = sqlite3.connect((root/'order/private/actions.sqlite').as_uri()+'?mode=ro',uri=True)
    check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'order db')
    check(db.execute('SELECT count(*) FROM plays').fetchone()==(20,),'order n')
    for x in lives.values():
        if x.arm!='whole':
            continue
        raw,pick,answer = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',
                                     (lane(x),)).fetchone()
        view = json.loads(raw)
        check(view==rotated(x.view) and answer,lane(x))
        actions = [json.loads(r[0]) for r in db.execute(
            'SELECT action FROM moves WHERE lane=? ORDER BY rowid',(lane(x),))]
        check(len(actions)==2 and actions[0][0]=='take' and int(actions[0][1])==pick,lane(x))
        check(actions[1][0]=='sail' and parse(view,pick,actions[1][1:])==json.loads(answer),lane(x))
        source = (pick+1)%4+1 if pick else 0
        yield x,pick,source,json.loads(answer)


def report(root,lives):
    comparison = Counter()
    total = [0]*5
    scores = []
    for x,pick,src,ans in results(root,lives):
        cols = attraction(x,lives)
        n = x.answer['codes'].count('M')
        if not x.pick or not pick:
            same = 'decline'
        elif src==x.pick:
            same = 'same_item'
        elif x.pick==pick:
            same = 'same_position'
        else:
            same = 'other'
        comparison[same] += 1
        print(*x.key,x.pick,pick,src,n,ans['codes'].count('M'),same)
        if x.pick:
            weights = [src==x.pick,best_weight(cols[0],x.pick-1),best_weight(cols[1],x.pick-1),
                       best_weight(cols[2],x.pick-1),0.25]
            scores.append(weights)
            total = [a+n*b for a,b in zip(total,weights)]
    print(comparison)
    print('shadow, accuracy, appeal, agreement, random: matches',*map(sum,zip(*scores)))
    print('captures of original inheritance',total)


if __name__=='__main__':
    os.umask(0o077)
    base = Path(sys.argv[1]).resolve()
    {'init':prepare,'report':report}[sys.argv[2]](base,audit(base))
