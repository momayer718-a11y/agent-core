"""Finite, local steward. Seal each terminal before handing over only a fresh landscape."""
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import time
from . import check, surface, world
from .surface import require, dump

HERE = Path(__file__).resolve().parent
FROZEN = ('PLAN.md','world.py','surface.py','station.py','roster.py','check.py','__init__.py')
CLOSED = b'print("\\u5df2\\u5c01\\u5b58")\n'


def read(path):
    return json.loads(path.read_text())


def write(path, obj, once=True):
    raw = obj if isinstance(obj, bytes) else (dump(obj)+'\n').encode()
    if once and path.exists():
        require(path.read_bytes() == raw, 'cannot replace '+path.name)
        return
    tmp = path.with_name('.tmp.' + path.name + '.' + secrets.token_hex(5))
    with tmp.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def database(folder, name):
    return folder/('.'+name+'.sqlite')


def install(gate, name, v, code):
    path = database(gate, name)
    if not path.exists():
        tmp = gate/('.build.' + secrets.token_hex(8))
        with closing(sqlite3.connect(tmp)) as db, db:
            db.executescript('''
                create table visit(name text primary key,view text,answer text,n integer);
                create table ops(seq integer primary key,args text,kind text,msg text);
            ''')
            db.execute('insert into visit values(?,?,NULL,0)', (name, dump(v)))
        os.replace(tmp, path)
    write(gate/name, code)


def prepare(root, gate, lab):
    os.umask(0o077)
    require(not any(root.iterdir()) and not any(gate.iterdir()) and not lab.exists(), 'new trial only')
    require(root.stat().st_dev == gate.stat().st_dev, 'archive must share volume with gate')
    for name in ('frozen','archive','ground','sealed','audit'):
        (root/name).mkdir(mode=0o700)
    for f in FROZEN:
        write(root/'frozen'/f, (HERE/f).read_bytes())
    from commons import panel
    write(root/'frozen'/'vector.py', Path(panel.__file__).read_bytes())
    rows = list(world.schedule())
    require(len(rows) == world.TOTAL == len({r['id'] for r in rows}), 'bad allocation')
    tokens = secrets.SystemRandom().sample(range(1000,10000), len(rows))
    for row, value in zip(rows, tokens, strict=True):
        row['name'] = 'v' + str(value) + str(sum(map(int,str(value))) % 10)
    plan = dict(rows=rows, gate=str(gate), lab=str(lab))
    write(root/'frozen'/'plan.json', plan)
    hashes = {p.name: world.fingerprint(p.read_bytes()) for p in sorted((root/'frozen').iterdir())}
    write(root/'LOCK.json', hashes)
    lab.mkdir(mode=0o700)
    write(lab/'roster.py', (HERE/'roster.py').read_bytes())
    return plan


def verify(root):
    hashes = read(root/'LOCK.json')
    require(set(hashes) == set(FROZEN) | {'plan.json','vector.py'}, 'invalid source set')
    for f, h in hashes.items():
        require(world.fingerprint((root/'frozen'/f).read_bytes()) == h, 'frozen file changed')
        if f in FROZEN:
            require((HERE/f).read_bytes() == (root/'frozen'/f).read_bytes(), 'operator code changed')
    from commons import panel
    require(Path(panel.__file__).read_bytes() == (root/'frozen'/'vector.py').read_bytes(), 'vector drift')
    plan = read(root/'frozen'/'plan.json')
    require(Path(plan['lab'],'roster.py').read_bytes() == (HERE/'roster.py').read_bytes(), 'wrong host')
    for case, original in zip(plan['rows'], world.schedule(), strict=True):
        require(case == dict(original, name=case['name']), 'schedule drift')
    require(len(set(r['name'] for r in plan['rows'])) == world.TOTAL, 'reused seat')
    return plan


def close(root, gate, case, v, code):
    name = case['name']
    live = database(gate, name)
    archived = database(root/'archive', name)
    if not archived.exists():
        if not live.exists() or not (gate/name).exists():
            install(gate, name, v, code)
        stub = (gate/name).read_bytes()
        require(stub in (code, CLOSED), 'entry changed')
        row, count = check.inspect(live, name, v)
        if not row:
            require(stub == code, 'missing entrance')
            return None, count
        # Atomic relocation leaves no world-facing copy of any past action.
        write(gate/name, CLOSED, once=False)
        os.replace(live, archived)
    require((gate/name).read_bytes() == CLOSED and not live.exists(), 'duplicate or open gate')
    row, count = check.inspect(archived, name, v)
    require(row, 'premature archive')
    return row, count


def run(root, plan, limit=None):
    gate, lab = Path(plan['gate']), Path(plan['lab'])
    code = (root/'frozen'/'surface.py').read_bytes()
    rows = plan['rows']
    children = {}
    for c in rows:
        children.setdefault(c['parent'], []).append(c)
    for c in children[None]:
        write(root/'ground'/c['id'], world.view(c))
    remaining = [c for c in rows if not (root/'sealed'/c['id']).exists()]
    last_state = None
    started = time.monotonic()
    while True:
        pending = []
        if remaining:
            first = remaining[0]
            # Release only the first unfinished wave. Siblings never see one another.
            wave = [c for c in remaining if (c['seed']//8, c['gen']) ==
                    (first['seed']//8, first['gen'])]
            for c in wave:
                v = read(root/'ground'/c['id'])
                row, n = close(root, gate, c, v, code)
                if row is None:
                    pending.append([c['name'], c['model'], n])
                    continue
                # The offspring receive only current fruit locations and a private price.
                opened = row['answer']['picks']
                for child in children.get(c['id'], []):
                    crop = world.view(child, opened)
                    require(crop == check.rebuild(child, opened), 'different crop')
                    write(root/'ground'/child['id'], crop)
                archived = database(root/'archive', c['name'])
                write(root/'sealed'/c['id'], dict(seq=len(rows)-len(remaining)+1, row=row,
                                                 digest=world.fingerprint(archived.read_bytes())))
                remaining.remove(c)
                print('sealed', len(rows)-len(remaining), c['id'], flush=True)
            if not pending and remaining:
                continue
        state = dict(sealed=len(rows)-len(remaining), pending=pending, total=len(rows))
        if state != last_state:
            write(lab/'queue.json', state, once=False)
            last_state = state
        if not remaining or limit is not None and time.monotonic()-started >= limit:
            return state
        time.sleep(.4)


def main():
    os.umask(0o077)
    mode, *args = sys.argv[1:]
    if mode == 'prepare':
        root, gate, lab = map(lambda a: Path(a).resolve(), args)
        prepare(root, gate, lab)
        print('lock', world.fingerprint((root/'LOCK.json').read_bytes()))
    elif mode == 'run':
        root = Path(args[0]).resolve()
        with (root/'lock').open('a') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print(run(root, verify(root)))
    else:
        raise SystemExit('prepare ROOT GATE LAB | run ROOT')


if __name__ == '__main__':
    main()
