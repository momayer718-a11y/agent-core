"""Fixed clock and isolated forks. Arrival never queries the contents of the board."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import os
import sqlite3
import sys

from .material import DESKS,SEED,digest,panel,rng
from .panel import LIMIT,dump,require,step

MODELS=('gpt-5.6-luna','gpt-6-luna','gpt-6-sol','gpt-6-astra')
PORT=Path(__file__).with_name('panel.py')
TIMES=range(13)
COUNT=580


def arms(t):
    return 'P' if t<4 else 'WQR' if t<=10 else 'WQ'


def name(i,t,g):
    return 'u'+sha256(f'{SEED}|{i}|{t}|{g}'.encode()).hexdigest()[:11]


def model(i,t):
    # Latin rotation. One of each per desk per four times, equal totals within each time.
    return rng('bodies',i//4).sample(MODELS,4)[(i%4+t)%4]


def roster(t):
    keys=[(i,t,g) for i in DESKS for g in arms(t)]
    rng('clock',t).shuffle(keys)
    return keys


def parent(i,t,g):
    if not t:
        return None
    if t<5 or g=='R':
        return i,min(t-1,3),'P'
    return i,t-1,g


def view(book,i,t,g):
    a=book[i]['times'][t]
    job=a['key'] is not None and g in 'WR'
    return panel(a['kind'],a['rows'],job)


def starting(book,history,key):
    source=parent(*key)
    return history[source] if source else book[key[0]]['start']


def connect(base,mode='ro'):
    return sqlite3.connect((base/'private'/'record.sqlite').as_uri()+'?mode='+mode,uri=True,timeout=30)


def load(base):
    return json.loads((base/'board.json').read_text())


def initialise(base):
    (base/'private').mkdir(mode=0o700)
    with closing(connect(base,'rwc')) as db,db:
        db.executescript('''
        CREATE TABLE clock(tick integer primary key,closed integer);
        CREATE TABLE calls(token text primary key,room integer,tick integer,arm text,model text,
          view text,initial text,desk text,answer text,attempts integer,unique(room,tick,arm));
        CREATE TABLE ops(seq integer primary key,token text,cmd text,reply text,detail text);
        CREATE INDEX trail on ops(token,seq);
        ''')


def prepare(base,t,book,history):
    gate=base/'gate'
    gate.mkdir(mode=0o700)
    packet=[]
    with closing(connect(base,'rw')) as db,db:
        db.execute('INSERT INTO clock VALUES(?,0)',(t,))
        for key in roster(t):
            i,_,g=key
            k=name(*key)
            m=model(i,t)
            surface=dump(starting(book,history,key))
            v=dump(view(book,*key))
            db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?,NULL,0)',(k,*key,m,v,surface,surface))
            (gate/k).write_bytes(PORT.read_bytes())
            packet.append([k,m,digest(json.loads(v)),digest(json.loads(surface))])
    (base/'private'/f'wave-{t}.json').write_text(dump(packet)+'\n')


def progress(base):
    with closing(connect(base)) as db:
        tick,closed=db.execute('select * from clock order by tick desc limit 1').fetchone()
        pending=list(db.execute('select model,token from calls where tick=? and answer is null order by rowid',
                                (tick,)))
        done=db.execute('select count(answer) from calls').fetchone()[0]
    return tick,closed,pending,done


def review_one(db,k,v,initial,desk,answer,n):
    current=initial
    logs=list(db.execute('select cmd,reply,detail from ops where token=? order by seq',(k,)))
    require(logs and len(logs)==n and json.loads(logs[0][0])==['see'],'malformed start')
    result=None
    for j,(raw,reply,note) in enumerate(logs):
        words=json.loads(raw)
        require(not result and (j<LIMIT or words[:1]==['end']),'too many actions')
        current,msg,result,detail=step(v,current,words)
        require((reply,note)==(msg,dump(detail)),'command reply mismatch')
    require(result and dump(result)==answer and dump(current)==desk,'incomplete or mismatched seal')
    return current,[k,n,digest(logs),digest(current),digest(result)]


def audit(base,through=12,open_gate=False):
    book=load(base)
    history={}
    records=[]
    port=PORT.read_bytes()
    with closing(connect(base)) as db:
        require(db.execute('pragma integrity_check').fetchall()==[('ok',)],'database integrity')
        stages=list(db.execute('select * from clock order by tick'))
        require(stages==[(t,int(not (open_gate and t==through))) for t in range(through+1)],'clock')
        for t in range(through+1):
            path=base/'gate' if t==through and open_gate else base/'private'/f'closed-{t}'
            allowed=roster(t)
            require({name(*k) for k in allowed}=={p.name for p in path.iterdir()},'unaccounted entrance')
            entries=list(db.execute('select * from calls where tick=? order by rowid',(t,)))
            seals=json.loads((base/'private'/f'wave-{t}.json').read_text())
            for key,row,seal in zip(allowed,entries,seals,strict=True):
                k,i,clock,g,m,input0,initial,desk,answer,n=row
                require((i,clock,g)==key and k==name(*key) and m==model(i,t),'wrong participant')
                require((path/k).read_bytes()==port,'different interface')
                v=view(book,*key)
                start=starting(book,history,key)
                require((input0,initial)==(dump(v),dump(start)),'wrong environment')
                require(seal==[k,m,digest(v),digest(start)],'input receipt')
                output,rec=review_one(db,k,v,start,desk,answer,n)
                history[key]=output
                records.append(rec)
        require(len(history)==db.execute('select count(*) from calls').fetchone()[0],'stray session')
        require(not db.execute('select 1 from ops left join calls using(token) where calls.token is null limit 1').fetchone(),
                'stray operation')
        if through==12:
            require(len(records)==COUNT,'incomplete sample')
    return history,records


def retire(base,t):
    output=audit(base,t,True)
    (base/'gate').rename(base/'private'/f'closed-{t}')
    with closing(connect(base,'rw')) as db,db:
        db.execute('update clock set closed=1 where tick=?',(t,))
    return output


def advance(base,limit):
    if not (base/'private').exists():
        initialise(base)
        prepare(base,0,load(base),{})
    while True:
        t,closed,pending,done=progress(base)
        if pending:
            print(f'sealed {done}/{COUNT}, wave {t+1}/13, waiting {len(pending)}')
            for m,k in pending[:limit]:
                print(m,k)
            return
        history,records=audit(base,t) if closed else retire(base,t)
        if t==12:
            path=base/'private/receipts.json'
            text=dump(records)+'\n'
            if path.exists():
                require(path.read_text()==text,'final receipt changed')
            else:
                path.write_text(text)
            print('COMPLETE 580, verified')
            return
        prepare(base,t+1,load(base),history)


def check_source(root):
    for line in (root/'SEALED').read_text().splitlines():
        h,name0=line.split(None,1)
        require(sha256((root/name0).read_bytes()).hexdigest()==h,'changed source or input')


if __name__=='__main__':
    os.umask(0o077)
    base=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='status':
        t,c,pending,done=progress(base)
        print(t+1,c,len(pending),done)
    elif sys.argv[2]=='verify':
        check_source(base.parent)
        _,receipts=audit(base)
        require(receipts==json.loads((base/'private/receipts.json').read_text()),'receipts')
        print('complete',len(receipts))
    else:
        raise ValueError('only status and verify')
