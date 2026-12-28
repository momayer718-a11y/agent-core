"""Host side of the drifting charts experiment. Entrants receive gate.py only."""
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import sys

MODELS = ('5.6-luna','6-luna','6-sol','6-astra')
ARMS = ('bare','whole','half','graft')


def rng(*parts):
    return random.Random('drifting-v1-'+'-'.join(map(str,parts)))


def tag(i,t,k):
    return 'z'+hashlib.sha256(f'shoal-v1-{i}-{t}-{k}'.encode()).hexdigest()[:6]


def truth(i):
    sky = list('AB'*12)
    rng(i,'sky').shuffle(sky)
    return ''.join(sky)


def design(i,t,k):
    # Three mutually orthogonal 4x4 Latin squares over the four element field.
    arm = ARMS[i^k^((t-1)%4)] if t else 'bare'
    quality = (7,9,10,11)[(0,2,3,1)[i]^k^((0,1,3,2,1,0)[t])]
    want = 'AB'[((0,3,1,2)[i]^k^t)&1]
    return arm,quality,want


def make(i,t,k,parents):
    arm,q,want = design(i,t,k)
    radar = ['?']*24
    sky = truth(i)
    for n,j in enumerate(rng(i,t,k,'sensor').sample(range(24),12)):
        radar[j] = sky[j] if n<q else ('B' if sky[j]=='A' else 'A')
    view = dict(want=want,quality=q,radar=''.join(radar),items=[])
    sources = []
    if arm!='bare':
        order = rng(i,t,k,'order').sample(range(4),4)
        for a in order:
            b = (a+1+(i+t)%3)%4 if arm=='graft' else a
            body = parents[a]['body']
            if arm=='half':
                present = rng(i,t,k,a,'mask').sample(range(24),12)
                body = ''.join(ch if j in present else '?' for j,ch in enumerate(body))
            view['items'].append(dict(body=body,route=parents[b]['route']))
            sources.append((a,b))
    return view,sources


def prepare(root,t,islands):
    script = Path(__file__).with_name('gate.py')
    with sqlite3.connect(root/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE IF NOT EXISTS plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS moves(lane TEXT,action TEXT)')
        for i in islands:
            parents = []
            if t:
                for k in range(4):
                    row = db.execute('SELECT answer FROM plays WHERE lane=?',(tag(i,t-1,k),)).fetchone()
                    if not row or row[0] is None:
                        raise ValueError('unfinished parent')
                    parents.append(json.loads(row[0]))
            for k in range(4):
                v,_ = make(i,t,k,parents)
                lane = tag(i,t,k)
                picked = None if v['items'] else 0
                db.execute('INSERT INTO plays VALUES(?,?,?,NULL)',(lane,json.dumps(v),picked))
                shutil.copyfile(script,root/'gate'/lane)
                print(i,t,MODELS[k],lane,*design(i,t,k))


def status(root,t,close=False):
    with sqlite3.connect((root/'private/actions.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        for i in range(4):
            for k in range(4):
                lane = tag(i,t,k)
                row = db.execute('SELECT picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
                if not row:
                    continue
                if row[1] and close:
                    gate = root/'gate'/lane
                    if gate.is_file() and gate.read_bytes()==Path(__file__).with_name('gate.py').read_bytes():
                        gate.unlink()
                print(i,t,MODELS[k],lane, 'done' if row[1] else 'opened' if row[0] else 'ready')


if __name__=='__main__':
    os.umask(0o077)
    root = Path(sys.argv[1]).resolve()
    cmd,t = sys.argv[2],int(sys.argv[3])
    if cmd=='init':
        prepare(root,t,list(map(int,sys.argv[4:])) or range(4))
    elif cmd in ('status','retire'):
        status(root,t,cmd=='retire')
    else:
        raise ValueError(cmd)
