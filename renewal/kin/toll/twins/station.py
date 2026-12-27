"""Finite, local lab steward. Only the public surface and a random gate are delegated."""
import fcntl
import os
from pathlib import Path
import secrets
import sys
import time

from loam import station as s
from . import check, pages, origins
from .surface import require, dump
from loam.world import fingerprint
from . import world as w

HERE = w.HERE
LOAM = HERE.parents[3]/'loam'


def sources():
    names = ('PLAN.md','station.py','world.py','surface.py','check.py','orders.json','roster.py','__init__.py','verify.py','pages.py','audit.py','origins.py','origins.json')
    files = {f: HERE/f for f in names}
    files['roster.py']=HERE.parents[1]/'roster.py'
    files['host-review.py']=HERE.parents[1]/'audit.py'
    files['toll-world.py']=HERE.parent/'world.py'
    files['toll-surface.py']=HERE.parent/'surface.py'
    for name in ('surface','station','check','world','reconcile'):
        files['loam-'+name+'.py'] = LOAM/(name+'.py')
    return files


def prepare(root,gate,lab,gen,previous=None,stores=None):
    require(gen in w.STAGES and (gen==1)==(previous is None),'wrong predecessor')
    require(origins.build()==w.cases(),'old actions and direct assembly disagree')
    links=pages.incoming(gen,stores)
    if gen>1:
        prior=verify(previous)
        h,roster,state=snapshot(previous,prior)
        require(prior['gen']==gen-1 and state['complete'] and not state['pending']
                and h==pages.replay(gen-1,stores=stores) and links==w.handover(gen,h),'prior mismatch')
        for b,t in w.order(2):
            if t.endswith('V'):
                state=s.read(previous/'sealed'/w.key(b,t[:2]))['state']
                require(w.display(state,w.row(b)['later'])==links[w.key(b,t)],'wrong graph delivered')
        require(all((Path(prior['gate'])/k).read_bytes()==s.CLOSED for _,k in roster),
                'prior entrance still active')
    require(not any(root.iterdir()) and not any(gate.iterdir()) and not lab.exists(),
            'only a new private workspace')
    require(root.stat().st_dev == gate.stat().st_dev, 'need shared volume')
    for n in ('frozen','sealed','archive','ground','audit','visits','transfer'):
        (root/n).mkdir(mode=0o700)
    for name, path in sources().items():
        s.write(root/'frozen'/name, path.read_bytes())
    tokens = secrets.SystemRandom().sample(range(1000, 10000), w.SIZE[gen])
    names = ['v'+str(n)+str(sum(map(int, str(n))) % 10) for n in tokens]
    private = dict(gate=str(gate), lab=str(lab), names=names, gen=gen)
    s.write(root/'frozen'/'contacts.json',links if links is not None else {})
    s.write(root/'frozen'/'private.json', private)
    s.write(root/'LOCK.json', {p.name: fingerprint(p.read_bytes()) for p in (root/'frozen').iterdir()})
    if gen==1:
        for b in origins.CASES:
            for side in w.SIDES:
                s.write(root/'transfer'/w.key(b,side),w.present(b,side))
    lab.mkdir(mode=0o700)
    s.write(lab/'roster.py', (root/'frozen'/'roster.py').read_bytes())
    return verify(root)


def verify(root):
    assets, frozen = sources(), s.read(root/'LOCK.json')
    require(set(frozen) == set(assets) | {'private.json','contacts.json'}, 'source mismatch')
    for name, digest in frozen.items():
        data = (root/'frozen'/name).read_bytes()
        require(fingerprint(data) == digest and (name not in assets or data == assets[name].read_bytes()),
                'source changed '+name)
    plan = s.read(root/'frozen'/'private.json')
    require(len(set(plan['names'])) == len(plan['names']) == w.SIZE[plan['gen']] and
            Path(plan['lab'], 'roster.py').read_bytes() == assets['roster.py'].read_bytes() and
            (assets['orders.json'].read_text() == dump(w.parameters())+'\n'), 'schedule changed')
    if plan['gen']==1:
        for b in origins.CASES:
            for side in w.SIDES:
                require(s.read(root/'transfer'/w.key(b,side))==w.present(b,side),'wrong initial graph')
    return plan


def checked(root, c, name, entry, details=False):
    db = s.database(root/'archive', name)
    require(entry['name'] == name and entry['case'] == c and
            fingerprint(db.read_bytes()) == entry['digest'], 'archive mismatch')
    row, n = check.inspect(db, name, c['view'], details=details)
    require(row and {k:v for k,v in row.items() if k != 'ops'} == entry['row'], 'archive drift')
    info = check.info(row, entry['seq'])
    result = w.derive(c, info)
    require(row['answer']==dict(mode='pass' if info['end'] is None else 'take',
            **{k:result['answer'][k] for k in ('picks','score','parts')}),'private score gap')
    require(entry['state']==(w.consequence(result) if c['gen']==1 else None),'different physical consequence')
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


def incoming(root,g):
    rows=s.read(root/'frozen'/'contacts.json')
    require((g==1)==(not rows),'handover size')
    return rows if g!=1 else None


def snapshot(root, plan, write=False):
    gate = Path(plan['gate'])
    code = (root/'frozen'/'surface.py').read_bytes()
    history, roster = {}, []
    for stage in (plan['gen'],):
        pending = []
        cases = w.wave(stage,incoming(root,stage))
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
                    action=w.derive(c,check.info(row,seq))
                    record['state']=w.consequence(action) if stage==1 else None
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
    done = not pending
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
    if action == 'prepare' and len(sys.argv) in (6,7):
        prepare(root,Path(sys.argv[3]).resolve(),Path(sys.argv[4]).resolve(),int(sys.argv[5]),
                Path(sys.argv[6]).resolve() if len(sys.argv)==7 else None)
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
