"""One untouched generation downstream from the randomized menu intervention."""
from collections import Counter
from pathlib import Path
import json
import os
import shutil
import sqlite3
import sys

from . import gate, menu
from .audit import audit, check
from .host import MODELS, rng, tag, truth
from .swap import flip


def sources(root,lives):
    data = {}
    src = (root/'menu/private/actions.sqlite').as_uri()+'?mode=ro'
    with sqlite3.connect(src,uri=True) as db:
        for i,k,t,lane,sites,v,selected in menu.menus(root,lives):
            raw,pick,ans = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
            check(v==json.loads(raw) and ans and 0<=pick<=4,lane)
            data[i,k,t] = sites,json.loads(ans)
    return data


def sensor(i,k,sites):
    sky = truth(i)
    draw = rng('relay sensors',i,k)
    observed = draw.sample(sites,3) + draw.sample([j for j in range(24) if j not in sites],9)
    error = draw.choice(observed)
    return ''.join(('?' if j not in observed else flip(c) if j==error else c)
                   for j,c in enumerate(sky))


def cohort(data):
    for n in rng('relay order').sample(range(16),16):
        i,p = divmod(n,4)
        k = (p+1)%4
        sites = data[i,p,1][0]
        radar = sensor(i,k,sites)
        want = 'AB'[((0,3,1,2)[i]^k)&1]
        for t in rng('relay order',i,k).sample([0,1],2):
            anchors,old = data[i,p,t]
            check(anchors==sites, 'same manipulation')
            v = dict(radar=radar,quality=11,want=want,items=[dict(body=old['body'],route=old['route'])])
            yield i,k,t,'r'+tag(i,12+t,k)[1:],sites,v


def prepare(root,lives):
    data = sources(root,lives)
    folder = root/'relay'
    folder.mkdir(mode=0o700)
    (folder/'gate').mkdir()
    (folder/'private').mkdir()
    with sqlite3.connect(folder/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE moves(lane TEXT,action TEXT)')
        for i,k,t,lane,sites,v in cohort(data):
            db.execute('INSERT INTO plays VALUES(?,?,1,NULL)',(lane,json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('gate.py'),folder/'gate'/lane)
            print(MODELS[k],lane)


def outcomes(root,parents):
    src = (root/'relay/private/actions.sqlite').as_uri()+'?mode=ro'
    data = {}
    with sqlite3.connect(src,uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'relay db')
        check(db.execute('SELECT count(*),count(answer) FROM plays').fetchone()==(32,32),'relay n')
        check(db.execute('SELECT count(*) FROM moves').fetchone()==(32,),'relay moves')
        for i,k,t,lane,sites,v in cohort(parents):
            p=(k-1)%4
            old=parents[i,p,t][1]
            raw,pick,ans=db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
            check(json.loads(raw)==v and pick==1 and ans,lane)
            check(v['items'][0]==dict(body=old['body'],route=old['route']),'untouched')
            check(sum(v['radar'][j]=='?' for j in sites)==3,'exposure')
            check(v['radar'].count('?')==12 and sum(x==y for x,y in zip(v['radar'],truth(i)))==11,'quality')
            moves=[json.loads(r[0]) for r in db.execute('SELECT action FROM moves WHERE lane=?',(lane,))]
            check(len(moves)==1 and moves[0][0]=='sail',lane)
            check(gate.parse(v,1,moves[0][1:])==json.loads(ans),lane)
            data[i,p,t] = v,json.loads(ans)
    return data


def compare(parents,data,omit=()):
    counts = {f:Counter() for f in ('blind','seen','all','other')}
    for i in range(4):
        sky=truth(i)
        for p in range(4):
            if (i,p) in omit:
                continue
            sites,x = parents[i,p,1]
            other,y = parents[i,p,0]
            a,u = data[i,p,1]
            b,v = data[i,p,0]
            check(sites==other and a['radar']==b['radar'] and a['want']==b['want'],'pair')
            for j,z in enumerate(sky):
                before = int(x['body'][j]==z)-int(y['body'][j]==z)
                after = int(u['body'][j]==z)-int(v['body'][j]==z)
                blind = a['radar'][j]=='?'
                old_none = 'M' not in (x['codes'][j],y['codes'][j])
                new_none = 'M' not in (u['codes'][j],v['codes'][j])
                for label in (('blind' if blind else 'seen','all') if j in sites else ('other',)):
                    c=counts[label]
                    c['n']+=1
                    c['old net']+=before
                    c['net']+=after
                    c['follow']+=after>0
                    c['reverse']+=after<0
                    c['true hits']+=u['body'][j]==z
                    c['false hits']+=v['body'][j]==z
                    c['wrong radar']+=not blind and a['radar'][j]!=z
                    if not blind:
                        c['radar adopted']+=int(a['radar'][j]==u['body'][j])+int(b['radar'][j]==v['body'][j])
                    c['old follow']+=before>0
                    c['two steps']+=before>0 and after>0
                    c['reversed second step']+=before>0 and after<0
                    c['reversed second after unmarked']+=before>0 and old_none and after<0
                    c['old follow unmarked']+=before>0 and old_none
                    c['two steps old unmarked']+=before>0 and old_none and after>0
                    c['unmarked throughout']+=before>0 and old_none and after>0 and new_none
                    c['unmarked reversal']+=before>0 and old_none and after<0 and new_none
                    if before>0:
                        c['new M on true']+=u['codes'][j]=='M'
                        c['new M on false']+=v['codes'][j]=='M'
    return counts


def report(root,lives):
    parents=sources(root,lives)
    data=outcomes(root,parents)
    from .nulls import combine, moments
    for mask in ('all','blind','seen'):
        effects = []
        for (i,p,t),(sites,x) in parents.items():
            if not t:
                continue
            v,a = data[i,p,1]
            _,b = data[i,p,0]
            sky=truth(i)
            effects.append(sum(int(a['body'][j]==sky[j])-int(b['body'][j]==sky[j])
                               for j in sites if mask=='all' or (v['radar'][j]=='?')==(mask=='blind')))
        hist = Counter({0:1})
        for m in effects:
            hist=combine(hist,Counter((m,-m)))
        print('relay pairs',mask,effects,moments(hist,sum(effects)))
    for label,c in compare(parents,data).items():
        print('relay',label,dict(c))
    for (i,p,t),(sites,x) in parents.items():
        if t!=1:
            continue
        y=parents[i,p,0][1]
        v,u=data[i,p,1]
        _,w=data[i,p,0]
        for j in sites:
            first=(x['body'][j],y['body'][j])
            last=(u['body'][j],w['body'][j])
            if (i,p)==(1,3):
                print('relay case',j+1,'truth',truth(i)[j],'parent',first,
                      'radar',v['radar'][j],'child',last,'codes',
                      ''.join(a['codes'][j] for a in (x,y,u,w)))
            if (first[0]==truth(i)[j] and first[1]!=first[0] and last[0]!=last[1] and
                all(a['codes'][j]!='M' for a in (x,y,u,w))):
                print('no M chain',i,p,j+1,'forward',first==last,'sensor',v['radar'][j])
    # These are source-pair keys (island, previous model). They are never exclusions in the primary table.
    for omit in [((0,0),),((0,0),(2,2),(2,1))]:
        print('relay sensitivity',omit,[(k,c['n'],c['net'],c['two steps'],c['reversed second step'])
                                      for k,c in compare(parents,data,omit).items() if k!='other'])


if __name__=='__main__':
    os.umask(0o077)
    base=Path(sys.argv[1]).resolve()
    {'init':prepare,'report':report}[sys.argv[2]](base,audit(base))
