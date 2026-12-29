"""Offline checks for this directory. Run in Python 3.14 with -B. Optional --cpp and --full."""
from collections import Counter
import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent


def read(name):
    with (ROOT/name).open() as fp:
        return list(csv.DictReader(fp))


def frozen():
    return {path.name:hashlib.sha256(path.read_bytes()).hexdigest()
            for path in ROOT.iterdir() if path.is_file()}


def run(name):
    subprocess.run([sys.executable,"-B",name+".py"],cwd=ROOT,check=True)


def one():
    # Reconstruct panel.csv from three separate Python tables. Test both constant
    # completions of each saved witness. A budget leaf makes no prediction.
    import relay
    from world import road
    with (ROOT/'panel.csv').open() as stream:
        index=Counter(tuple(r) for r in csv.reader(stream))
    fresh=Counter()
    for kind,label in (("panel","bare"),("tree","field"),("active","clean")):
        with (ROOT/(label+'.csv')).open() as fp:
            rows=csv.reader(fp)
            next(rows)
            fresh.update((kind,*r) for r in rows)
    assert index==fresh
    for group in read('bare.csv'):
        d=group['heading']
        field=[r for r in read('field.csv') if r['heading']==d]
        assert sum(int(r['leaves']) for r in field)==int(group['nodes'])+1==int(group['leaves'])
        assert sum(int(r['weight']) for r in field)==1<<36
        assert all(int(r['leaves'])<<(36-int(r['known']))==int(r['weight']) for r in field)
        assert sum(int(r['weight']) for r in read('clean.csv')
                   if r['heading']==d)==int(group['active'])
    for r in read('maps.csv'):
        if r['result']=='budget':
            continue
        z=12+int(r['heading'])
        base=int(r['bits'])
        for bits in (base,base|(((1<<36)-1)^int(r['mask']))):
            start=(0,z,(16,0,0,0,0,0))
            t,idx,steps=relay.drive(16,bits,start)
            if t:
                assert r['result']=='gap' and t==int(r["time"])
                continue
            hits=sum(not s[0] and h for s,v,e,h in steps[idx:])
            assert len(steps)-idx==int(r["time"]) and hits==int(r['hits'])
            assert r['result']==('active' if hits else 'quiet')
            if hits:
                assert int(relay.far(road(6,bits),z))==int(r['far'])
                for field,rule in [('miss','miss'),('mute','later')]:
                    assert relay.drive(16,bits,start,rule)[0]==int(r[field])
    print("One strip: weighted totals, unclassified branches and witnesses OK",flush=True)


def two():
    import bridge
    from twins import OUT
    table=read('team.csv')
    def key(r):
        return tuple(r[v] for v in 'life p edge next length'.split())
    reverse={key(r):r for r in read('mirror.csv')}
    sample={key(r):r for r in read('trace.csv')}
    assert len(table)==len(reverse)==470 and len(sample)==430
    for r in table:
        assert int(r['halted'])==int(r['unresolved'])==0
        rv=reverse.pop(key(r))
        assert rv['leaves']==r['leaves'] and rv['weight']==r['strong']==r['every']==rv['every']
        if not int(rv['weight']):
            continue
        life,p,e,f,k=key(r)
        args=(int(life),int(p),int(e),tuple(map(int,f)),tuple(map(int,k)),
              int(r['hits']),int(r['miss']),int(r['mute']))
        row=sample.pop(key(r))
        example=bridge.physical(*args,int(row['bits']))
        assert example==tuple(int(row[v]) for v in ("absolute heavy light "+OUT).split())
        for board in (int(rv['bits']),int(rv['bits'])|int(rv['free'])):
            other=bridge.physical(*args,board)
            assert other[3:]==example[3:]
    assert not reverse and not sample
    print("Two carts: checked all timetable witnesses and reverse certificates",flush=True)


def cpp():
    with tempfile.TemporaryDirectory() as work:
        for name,dest in [('fast','panel'),('mirror','mirror')]:
            exe=str(Path(work)/name)
            subprocess.run(['c++','-O3','-std=c++17',str(ROOT/(name+'.cpp')),'-o',exe],check=True)
            blob=(ROOT/'team.csv').read_bytes() if name=="mirror" else b""
            got=subprocess.check_output([exe],input=blob)
            assert got==(ROOT/(dest+'.csv')).read_bytes()
            print(name,"matched all rows",flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be on')
    if set(sys.argv[1:])-{'--full','--cpp'}:
        raise ValueError('Use --full for all original Python generators and --cpp for C++17.')
    before=frozen()
    one()
    two()
    for name in ('gate','relay','truth','track','chain','proof','withdraw'):
        run(name)
    if '--cpp' in sys.argv:
        cpp()
    if '--full' in sys.argv:
        for name in ('first','replay','bridge','twins','bare'):
            run(name)
    assert before==frozen()
    print("PASS. No files changed.")


if __name__=="__main__":
    main()
