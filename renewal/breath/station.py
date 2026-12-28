"""Finite, local lab steward. Only the public surface and a random gate are delegated."""
import fcntl
import os
from pathlib import Path
import secrets
import sys
import time

from commons import panel
from loam import station as s, book
from . import check
from .surface import require, dump
from loam.world import fingerprint
from . import world as w

HERE = w.HERE
LOAM = HERE.parents[1]/'loam'


def sources():
    names = ('PLAN.md','station.py','world.py','surface.py','check.py','orders.json','roster.py')
    files = {f: HERE/f for f in names}
    files['vector.py'] = Path(panel.__file__)
    for label,path in w.PARENTS.items():
        files['source-'+label+'.md'] = path
    for name in ('book','surface','station','check','world'):
        files['loam-'+name+'.py'] = LOAM/(name+'.py')
    return files


def prepare(root, gate, lab):
    require(not any(root.iterdir()) and not any(gate.iterdir()) and not lab.exists(),
            'only a new private workspace')
    require(root.stat().st_dev == gate.stat().st_dev, 'need shared volume')
    for n in ('frozen','sealed','archive','ground','audit','visits','transfer'):
        (root/n).mkdir(mode=0o700)
    for name, path in sources().items():
        s.write(root/'frozen'/name, path.read_bytes())
    tokens = secrets.SystemRandom().sample(range(1000, 10000), w.MAX)
    names = ['v'+str(n)+str(sum(map(int, str(n))) % 10) for n in tokens]
    private = dict(gate=str(gate), lab=str(lab), names=names)
    s.write(root/'frozen'/'private.json', private)
    s.write(root/'LOCK.json', {p.name: fingerprint(p.read_bytes()) for p in (root/'frozen').iterdir()})
    lab.mkdir(mode=0o700)
    s.write(lab/'roster.py', (root/'frozen'/'roster.py').read_bytes())
    return verify(root)


def verify(root):
    assets, frozen = sources(), s.read(root/'LOCK.json')
    require(set(frozen) == set(assets) | {'private.json'}, 'source mismatch')
    for name, digest in frozen.items():
        data = (root/'frozen'/name).read_bytes()
        require(fingerprint(data) == digest and (name not in assets or data == assets[name].read_bytes()),
                'source changed '+name)
    plan = s.read(root/'frozen'/'private.json')
    require(len(set(plan['names'])) == len(plan['names']) == w.MAX and
            Path(plan['lab'], 'roster.py').read_bytes() == assets['roster.py'].read_bytes() and
            (assets['orders.json'].read_text() == dump(w.parameters())+'\n'), 'schedule changed')
    return plan


def checked(root, c, name, entry, details=False):
    db = s.database(root/'archive', name)
    require(entry['name'] == name and entry['case'] == c and
            fingerprint(db.read_bytes()) == entry['digest'], 'archive mismatch')
    row, n = check.inspect(db, name, c['view'], details=details)
    require(row and {k:v for k,v in row.items() if k != 'ops'} == entry['row'], 'archive drift')
    info = check.info(row, entry['seq'])
    result = w.derive(c, info)
    book.verify_private(row, result)
    return result, row


def close(root, gate, case, v, code):
    name = case['name']
    live = s.database(gate, name)
    archived = s.database(root/'archive', name)
    if not archived.exists():
        if not live.exists() or not (gate/name).exists():
            s.install(gate, name, v, code)
        stub = (gate/name).read_bytes()
        require(stub in (code, s.CLOSED), 'entry changed')
        row, count = check.inspect(live, name, v)
        if not row:
            require(stub == code, 'missing entrance')
            return None, count
        # Atomic relocation leaves no world-facing copy of any past action.
        s.write(gate/name, s.CLOSED, once=False)
        os.replace(live, archived)
    require((gate/name).read_bytes() == s.CLOSED and not live.exists(), 'duplicate or open gate')
    row, count = check.inspect(archived, name, v)
    require(row, 'premature archive')
    return row, count


def transfer(root, g, history, write):
    if g==1:
        return w.wave(g)
    folder = root/'transfer'
    rim = folder/'exterior.json'
    if g==2 and write and not (folder/'core-1.json').exists() and not rim.exists():
        s.write(rim, w.masks(history,1,True))
    interior = folder/f'core-{g-1}.json'
    if write and not interior.exists():
        s.write(interior, w.masks(history,g-1))
    inner = s.read(interior)
    require(inner == w.masks(history,g-1), 'interior mismatch')
    old = None
    if g==5:
        old = s.read(rim)
        require(old == w.masks(history,1,True), 'exterior mismatch')
    return w.wave(g,inner,old)


def snapshot(root, plan, write=False):
    gate = Path(plan['gate'])
    code = (root/'frozen'/'surface.py').read_bytes()
    history, roster = {}, []
    for stage in w.STAGES:
        pending = []
        if stage>1 and not write and not (root/'transfer'/f'core-{stage-1}.json').exists():
            return history, roster, dict(pending=[], sealed=len(history), complete=False)
        cases = transfer(root, stage, history, write)
        for c in cases:
            k, v = c['id'], c['view']
            pos = len(roster)
            name = plan['names'][pos]
            roster.append((c, name))
            ground = root/'ground'/k
            file = root/'sealed'/k
            if write and not file.exists():
                s.write(ground, c)
                row, n = close(root, gate, c | dict(name=name), v, code)
                if row is None:
                    require(not file.exists(), 'missing sealed visit')
                    pending.append([name, c['model'], n])
                    continue
                if not file.exists():
                    db = s.database(root/'archive', name)
                    seq = sum(p.name[:1].isdigit() for p in (root/'sealed').iterdir())+1
                    record = dict(name=name, case=c, seq=seq, digest=fingerprint(db.read_bytes()), row=row)
                    checked(root, c, name, record)
                    s.write(file, record)
                    print('sealed', seq, k, flush=True)
            if not file.exists():
                pending.append([name, c['model'], None])
                continue
            require(s.read(ground) == c and (gate/name).read_bytes() == s.CLOSED
                    and not s.database(gate, name).exists(), 'not withdrawn')
            history[k], _ = checked(root, c, name, s.read(file))
        if pending:
            break
    require(sorted(t['info']['seq'] for t in history.values()) == list(range(1, len(history)+1)),
            'noncontiguous seals')
    done = stage == 5 and not pending
    return history, roster, dict(pending=pending, sealed=len(history), complete=done)


def run(root, limit=36000):
    t0 = time.monotonic()
    previous = None
    while time.monotonic()-t0 < limit:
        plan = verify(root)
        _, _, state = snapshot(root, plan, write=True)
        if previous != state:
            s.write(Path(plan['lab'])/'queue.json', state, once=False)
            previous = state
        if state['complete']:
            print('complete', state['sealed'], flush=True)
            return
        time.sleep(1)
    raise TimeoutError('resume from existing receipts')


def main():
    os.umask(0o077)
    action = sys.argv[1]
    root = Path(sys.argv[2]).resolve()
    if action == 'prepare' and len(sys.argv) == 5:
        prepare(root, *[Path(x).resolve() for x in sys.argv[3:]])
        print('locked')
    elif action == 'run' and len(sys.argv) == 3:
        with (root/'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(root)
    elif action == 'verify' and len(sys.argv) == 3:
        history, roster, status = snapshot(root, verify(root))
        print('checked', len(history), 'issued', len(roster), 'complete', status['complete'])
    else:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
