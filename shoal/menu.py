"""Matched menus of genuine previous outputs with six sites experimentally changed."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import os
import shutil
import sqlite3
import sys

from . import active, gate, order, swap
from .audit import audit, check
from .host import MODELS, rng, tag


def pool(root, lives):
    charts = defaultdict(dict)
    for (i,t,k), x in lives.items():
        charts[i]['main', t, k] = x.answer
    for x, _, _, a in order.results(root,lives):
        i,t,k = x.key
        charts[i]['order', t, k] = a
    with sqlite3.connect((root/'active/private/actions.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        for i,k,t,lane,_,_ in active.readers(root,lives):
            raw, pick, ans = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?', (lane,)).fetchone()
            charts[i]['active', t, k] = json.loads(ans)
    return charts


def preview(v):
    stream = StringIO()
    with redirect_stdout(stream):
        gate.show(v, None)
    return stream.getvalue()


def menus(root, lives):
    charts = pool(root, lives)
    for n in rng('menu order').sample(range(16),16):
        i,k = divmod(n,4)
        src = ('main',5,(k+1)%4)
        draw = rng('menu',i,k)
        twins = list(swap.twins(i,k,charts[i][src]))
        blocked = {j+1 for j in twins[0][1]}
        eligible = [key for key,c in charts[i].items() if key!=src and blocked.isdisjoint(c['route'])]
        selected = [src] + draw.sample(eligible,3)
        draw.shuffle(selected)
        views = {}
        for t,sites,v in twins:
            edit = v['items'][0]['body']
            items = []
            for key in selected:
                original = charts[i][key]
                body = ''.join(edit[j] if j in sites else c for j,c in enumerate(original['body']))
                items.append(dict(body=body, route=original['route']))
            views[t] = dict(v,items=items)
        check(preview(views[0]) == preview(views[1]), 'mismatched preview')
        for a,b in zip(views[0]['items'],views[1]['items'],strict=True):
            check([j for j in range(24) if a['body'][j]!=b['body'][j]]==sites, 'unequal treatment')
            check(Counter(a['body'])==Counter(b['body']), 'unequal letter counts')
        for t in draw.sample([0,1],2):
            yield i,k,t,'u'+tag(i,10+t,k)[1:],sites,views[t],selected


def prepare(root,lives):
    folder = root/'menu'
    folder.mkdir(mode=0o700)
    (folder/'gate').mkdir()
    (folder/'private').mkdir()
    with sqlite3.connect(folder/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE moves(lane TEXT,action TEXT)')
        for i,k,t,lane,sites,v,selected in menus(root,lives):
            db.execute('INSERT INTO plays VALUES(?,?,NULL,NULL)', (lane,json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('gate.py'), folder/'gate'/lane)
            print(MODELS[k],lane)


def report(root,lives):
    src = (root/'menu/private/actions.sqlite').as_uri()+'?mode=ro'
    data, picks = {}, {}
    source_pool = Counter()
    with sqlite3.connect(src,uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)], 'menu')
        check(db.execute('SELECT count(*),count(answer) FROM plays').fetchone()==(32,32), 'menu n')
        check(db.execute('SELECT count(*) FROM moves').fetchone()==(64,), 'menu moves')
        for i,k,t,lane,sites,v,selected in menus(root,lives):
            raw,pick,ans = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?', (lane,)).fetchone()
            check(json.loads(raw)==v and 0<=pick<=4, lane)
            actions = [json.loads(r[0]) for r in db.execute(
                'SELECT action FROM moves WHERE lane=? ORDER BY rowid', (lane,))]
            check(len(actions)==2 and actions[0][0]=='take' and int(actions[0][1])==pick, lane)
            check(actions[1][0]=='sail' and gate.parse(v,pick,actions[1][1:])==json.loads(ans), lane)
            data[i,k,t] = sites,v,json.loads(ans)
            picks[i,k,t] = selected[pick-1] if pick else None
            if t:
                source_pool.update(key[0] for key in selected)
            if pick:
                old = v['items'][pick-1]['body']
                response = data[i,k,t][2]['body']
                if all(p!=q for p,q in zip(old,response)):
                    from .host import truth
                    print('full inversion',i,k,t,'radar matches, quality, before, after',
                          sum(p==q for p,q in zip(old,v['radar'])),v['quality'],
                          sum(p==q for p,q in zip(old,truth(i))),
                          sum(p==q for p,q in zip(response,truth(i))))
    print('menu provenance',dict(source_pool))
    swap.summarize(data,'menu')
    same = Counter()
    groups = Counter()
    for i in range(4):
        for k in range(4):
            pos,neg = picks[i,k,1],picks[i,k,0]
            if pos is None or neg is None:
                groups['declined'] += 1
            elif pos==neg:
                groups['same'] += 1
                same.update(swap.score(i,data[i,k,1],data[i,k,0]))
            else:
                groups['different'] += 1
    print('menu choices',dict(groups),'when same',dict(same))
    for skip in [((2,2),),((2,2),(2,1))]:
        total = Counter()
        for i in range(4):
            for k in range(4):
                if (i,k) not in skip:
                    total.update(swap.score(i,data[i,k,1],data[i,k,0]))
        print('menu omit',skip,'pairs',16-len(skip),dict(total))


if __name__=='__main__':
    os.umask(0o077)
    base = Path(sys.argv[1]).resolve()
    {'init':prepare, 'report':report}[sys.argv[2]](base,audit(base))
