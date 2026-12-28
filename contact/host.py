"""Private experiment conductor. Calls no model or network. Run from the frozen Lab copy."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

from . import world
from .port import dump, step, valid

EMPTY = {'felt': {}, 'looked': False}
PORT = Path(__file__).with_name('port.py')


def connect(base, mode='ro'):
    uri = (base/'private/actions.sqlite').as_uri()+'?mode='+mode
    return sqlite3.connect(uri, uri=True, timeout=30)


def frozen(base):
    return json.loads((base/'memory.json').read_text())


def initialise(base):
    old=frozen(base)
    valid(len(old)==16, 'old count')
    (base/'private').mkdir(mode=0o700)
    with closing(connect(base,'rwc')) as db, db:
        db.executescript('''
          CREATE TABLE meta(stage INTEGER PRIMARY KEY, sealed INTEGER NOT NULL);
          CREATE TABLE seats(token TEXT PRIMARY KEY, stage INTEGER NOT NULL, role TEXT, isle INTEGER,
                             plate INTEGER, model TEXT, panel TEXT, target TEXT, state TEXT,
                             receipt TEXT, UNIQUE(role,isle,plate));
          CREATE TABLE events(id INTEGER PRIMARY KEY, token TEXT, argv TEXT, reply TEXT);
          CREATE TABLE fires(wave INTEGER, isle INTEGER, source INTEGER, plate INTEGER,
                             incoming TEXT, prior TEXT, hot INTEGER, PRIMARY KEY(wave,isle,source,plate));
        ''')


def sparks(old,data,g):
    if g not in (1,2):
        return
    for i in world.ISLES:
        bank = 'A' if g==1 else 'D'
        contacts = world.marks(data,i,bank)
        sources = {-1:set(old[i]['M'])} if g==1 else {
            j:world.contacts(i,'B',data['B',i,j]) for j in sorted(world.original(old,data,i))}
        for src, incoming in sources.items():
            awake = world.touch(incoming,contacts)
            for j, trace in enumerate(contacts):
                yield (g,i,src,j,dump(sorted(incoming)),dump(sorted(trace)),int(j in awake))


def prepare(base,g,old,data):
    gate = base/'gate'
    gate.mkdir(mode=0o700)
    batch = world.roster(old,data,g)
    people=[]
    with closing(connect(base,'rw')) as db, db:
        db.execute('INSERT INTO meta VALUES(?,0)',(g,))
        db.executemany('INSERT INTO fires VALUES(?,?,?,?,?,?,?)', list(sparks(old,data,g)))
        for key in batch:
            role,i,j=key
            k=world.token(key)
            m=world.owner(role,i,j)
            v,t=world.setup(old,data,key)
            db.execute('INSERT INTO seats VALUES(?,?,?,?,?,?,?,?,?,NULL)',
                       (k,g,role,i,j,m,dump(v),dump(t),dump(EMPTY)))
            (gate/k).write_bytes(PORT.read_bytes())
            people.append([k,m])
    (base/'private'/f'roster-{g}').write_text(dump(people)+'\n')


def replay_one(db,k,v,t,state,receipt):
    current=EMPTY
    result=None
    log=list(db.execute('SELECT argv,reply FROM events WHERE token=? ORDER BY id',(k,)))
    valid(log and json.loads(log[0][0])==['see'],(k,'must see the panel'))
    for argv, reply in log:
        valid(result is None, (k,'already sealed'))
        current, message, result = step(v,t,current,json.loads(argv))
        valid(reply==message,(k,'response'))
    valid(result and dump(current)==state and dump(result)==receipt,(k,'action mismatch'))
    return result


def audit(base,through=3,open_gate=False):
    old=frozen(base)
    data={}
    receipts=[]
    with closing(connect(base)) as db:
        valid(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'integrity')
        stages=list(db.execute('SELECT * FROM meta ORDER BY stage'))
        valid(stages==[(g,int(not open_gate or g!=through)) for g in range(through+1)], 'stages')
        for g in range(through+1):
            directory=base/'gate' if g==through and open_gate else base/'private'/f'closed-{g}'
            expected=world.roster(old,data,g)
            roster=json.loads((base/'private'/f'roster-{g}').read_text())
            valid(roster==[[world.token(k),world.owner(*k)] for k in expected],(g,'model schedule'))
            valid({world.token(k) for k in expected}=={p.name for p in directory.iterdir()},(g,'doors'))
            entries=list(db.execute('SELECT * FROM seats WHERE stage=? ORDER BY rowid',(g,)))
            valid(list(db.execute('SELECT * FROM fires WHERE wave=? ORDER BY rowid',(g,)))
                  ==list(sparks(old,data,g)),(g,'contact history'))
            for key, record in zip(expected,entries,strict=True):
                k,stage,role,i,j,m,panel,target,state,result=record
                valid(key==(role,i,j) and k==world.token(key) and m==world.owner(*key),(k,'identity'))
                valid((directory/k).read_bytes()==PORT.read_bytes(),(k,'gate contents'))
                v,t=world.setup(old,data,key)
                valid((panel,target)==(dump(v),dump(t)),(k,'panel'))
                outcome=replay_one(db,k,v,t,state,result)
                data[key]=outcome
                receipts.append((k,m,sha256(dump(outcome).encode()).hexdigest()))
        valid(db.execute('SELECT COUNT(*) FROM seats').fetchone()[0]==len(data),'extra seats')
        valid(not db.execute('SELECT 1 FROM events LEFT JOIN seats USING(token) WHERE seats.token IS NULL').fetchone(),'stray event')
        valid(not db.execute('SELECT 1 FROM fires WHERE wave NOT IN (1,2) OR wave>?',(through,)).fetchone(),'stray event')
    if through==3:
        valid(len(data)==304,'all seats')
    return old,data,receipts


def progress(base):
    with closing(connect(base)) as db:
        stages=list(db.execute('SELECT * FROM meta ORDER BY stage'))
        valid(stages,'missing stage')
        g,closed=stages[-1]
        todo=list(db.execute('SELECT model,token FROM seats WHERE stage=? AND receipt IS NULL ORDER BY rowid',(g,)))
        done=db.execute('SELECT COUNT(receipt) FROM seats').fetchone()[0]
    return g,closed,todo,done


def retire(base,g):
    result=audit(base,g,True)
    (base/'gate').rename(base/'private'/f'closed-{g}')
    with closing(connect(base,'rw')) as db, db:
        db.execute('UPDATE meta SET sealed=1 WHERE stage=?',(g,))
    return result


def dispatch(base, count=12, start=False):
    # Coordinator requests fresh seats, then advances only after valid, sealed actions.
    if start and not (base/'private').exists():
        initialise(base)
        prepare(base,0,frozen(base),{})
    while True:
        g,closed,todo,done=progress(base)
        if todo:
            print(f'completed {done}/304, batch {g} pending {len(todo)}')
            for m,k in todo[:count]:
                print(m,k)
            return
        old,data,records=audit(base,g) if closed else retire(base,g)
        if g==3:
            (base/'private'/'receipts.json').write_text(dump(records)+'\n')
            print('COMPLETE 304, verified')
            return
        prepare(base,g+1,old,data)


if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    cmd=sys.argv[2]
    if cmd=='verify':
        print('verified actions',len(audit(root)[1]))
    elif cmd=='status':
        g,closed,todo,n=progress(root)
        print('stage',g,'closed',closed,'pending',len(todo),'sealed',n)
    elif cmd in ('start','next'):
        dispatch(root,int(sys.argv[3]) if len(sys.argv)>3 else 12,cmd=='start')
    else:
        raise ValueError('mode')
