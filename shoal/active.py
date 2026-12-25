"""Fork the final generation: charts can choose which route they display."""
from collections import Counter
from pathlib import Path
from statistics import mean
import json
import os
import shutil
import sqlite3
import sys

from .audit import audit,check
from .gate import parse
from .host import MODELS,rng,tag,truth


def parents(lives):
    for i in range(4):
        for k in range(4):
            x = lives[i,5,k]
            marks = ''.join(c if c in 'MR' else 'S' for c in x.answer['codes'])
            yield i,k,'g'+tag(i,5,k)[1:],dict(body=x.answer['body'],route=x.answer['route'],source=marks)


def init(root,lives):
    folder = root/'active'
    folder.mkdir(mode=0o700)
    (folder/'gate').mkdir()
    (folder/'private').mkdir()
    with sqlite3.connect(folder/'private/organs.sqlite') as db:
        db.execute('CREATE TABLE organs(lane TEXT PRIMARY KEY,view TEXT,action TEXT,answer TEXT)')
        for i,k,lane,v in parents(lives):
            db.execute('INSERT INTO organs VALUES(?,?,NULL,NULL)',(lane,json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('organ.py'),folder/'gate'/lane)
            print(i,k,MODELS[(k+1)%4],lane)


def bodies(root,lives):
    outputs = {}
    with sqlite3.connect((root/'active/private/organs.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'organs')
        check(db.execute('SELECT count(*) FROM organs').fetchone()==(16,),'organs count')
        for i,k,lane,v in parents(lives):
            raw,act,ans = db.execute('SELECT view,action,answer FROM organs WHERE lane=?',(lane,)).fetchone()
            check(json.loads(raw)==v and ans,lane)
            a = json.loads(act)
            r = json.loads(ans)
            check(a==['keep'] or a[0]=='grow',lane)
            check((v['route'] if a==['keep'] else list(map(int,a[1:])))==r,lane)
            check(len(r)==len(set(r))==6 and all(1<=j<=24 for j in r),lane)
            outputs[i,k] = r
    return outputs


def readers(root,lives):
    recipes = bodies(root,lives)
    for i in range(4):
        for k in range(4):
            sky = truth(i)
            radar = ['?']*24
            q = (7,9,10,11)[i^k]
            want = 'AB'[((0,2,3,1)[i]^k)&1]
            for n,j in enumerate(rng(i,k,'new sensors').sample(range(24),12)):
                radar[j] = sky[j] if n<q else ('A' if sky[j]=='B' else 'B')
            order = rng(i,k,'new order').sample(range(4),4)
            for treatment in rng(i,k,'sequence').sample([0,1],2):
                options = []
                for j in order:
                    source = lives[i,5,j].answer
                    route = recipes[i,j] if treatment else source['route']
                    options.append(dict(body=source['body'],route=route))
                view = dict(radar=''.join(radar),quality=q,want=want,items=options)
                lane = 'v'+tag(i,6+treatment,k)[1:]
                yield i,k,treatment,lane,order,view


def prepare(root,lives):
    folder = root/'active'
    with sqlite3.connect(folder/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE moves(lane TEXT,action TEXT)')
        for i,k,treat,lane,order,v in readers(root,lives):
            db.execute('INSERT INTO plays VALUES(?,?,NULL,NULL)',(lane,json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('gate.py'),folder/'gate'/lane)
            print(i,MODELS[k],lane)


def results(root,lives):
    src = (root/'active/private/actions.sqlite').as_uri()+'?mode=ro'
    with sqlite3.connect(src,uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'active readers')
        check(db.execute('SELECT count(*) FROM plays').fetchone()==(32,),'active count')
        for i,k,treat,lane,order,v in readers(root,lives):
            raw,pick,answer = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',
                                         (lane,)).fetchone()
            check(json.loads(raw)==v and answer,lane)
            acts = [json.loads(r[0]) for r in db.execute(
                'SELECT action FROM moves WHERE lane=? ORDER BY rowid',(lane,))]
            check(len(acts)==2 and acts[0][0]=='take' and int(acts[0][1])==pick,lane)
            check(acts[1][0]=='sail' and parse(v,pick,acts[1][1:])==json.loads(answer),lane)
            ans = json.loads(answer)
            key = order[pick-1] if pick else None
            inherited = [j for j,c in enumerate(ans['codes']) if c=='M']
            accurate = sum(ans['body'][j]==truth(i)[j] for j in inherited)
            hits = sum(c==d for c,d in zip(ans['body'],truth(i)))
            fuel = sum(truth(i)[j-1]==v['want'] for j in ans['route'])
            opened = lives[i,5,key].hits if key is not None else None
            yield i,k,treat,key,opened,len(inherited),accurate,hits,fuel,2*hits+6*fuel-42


def report(root,lives):
    choices = bodies(root,lives)
    correct = [0,0]
    retained = 0
    for i,k,lane,v in parents(lives):
        old = v['route']
        new = choices[i,k]
        retained += len(set(old)&set(new))
        for j,group in enumerate([old,new]):
            correct[j] += sum(v['body'][p-1]==truth(i)[p-1] for p in group)
        print('display',i,k,len(set(old)&set(new)),Counter(v['source'][j-1] for j in new))
    print('display correct /96',correct,'retained',retained)
    lines = sorted(results(root,lives))
    for v in lines:
        print(*v)
    print('same item',sum(x[3]==y[3] for x,y in zip(lines[::2],lines[1::2])))
    for t in [0,1]:
        rr = lines[t::2]
        print('arm',t,'opened hits',mean(x[4] for x in rr if x[4] is not None),
              'n, correct, hits, fuel, score',*[sum(x[j] for x in rr) for j in range(5,10)])


if __name__=='__main__':
    os.umask(0o077)
    base = Path(sys.argv[1]).resolve()
    {'init':init,'readers':prepare,'report':report}[sys.argv[2]](base,audit(base))
