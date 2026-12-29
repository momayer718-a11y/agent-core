"""Read-only verification for the complete directory. No installation or network."""
import sys
sys.dont_write_bytecode = True

from collections import Counter
import csv
import hashlib
import os
from pathlib import Path


def snapshot():
    return {p.name: (hashlib.sha256(p.read_bytes()).hexdigest(),p.stat().st_size,
                     p.stat().st_mtime_ns,p.stat().st_mode)
            for p in Path.cwd().iterdir() if p.is_file() and not p.name.startswith('.')}


def inventory():
    manifest = Path('SHA256SUMS.txt')
    records = [line.split('  ',1) for line in manifest.read_text().splitlines()]
    reference = {name:digest for digest,name in records}
    before = snapshot()
    assert len(records)==len(reference)
    assert set(reference) | {manifest.name} == set(before), 'unexpected or missing file'
    for name,value in reference.items():
        assert before[name][0]==value,name
    return before


def rows(name):
    with Path(name+'.csv').open() as source:
        yield from csv.DictReader(source)


def totals():
    one = {(r['arm'],r['started_wrong'],r['outcome']):int(r['count']) for r in rows('first')}
    for act in ('empty','hook','balance','fixed'):
        assert one[act,'1','still']==25920
    for act in ('cargo','friction'):
        assert [one[act,'1',status] for status in ('held','partial','still')]==[17426,6574,1920]

    for z,expected in zip('124',[(12418,4320,1326),(8544,8640,1910),(2378,17280,1272)]):
        dry = [r for r in rows('drag') if r['F2']==z and r['started_wrong']=='1']
        assert all(r['prediction']=='1' and r['now_right']<=r['was_right'] for r in dry)
        held = sum(int(r['count']) for r in dry if r['now_right']=='1')
        static = sum(int(r['count']) for r in dry if r['no_heat']=='1')
        contrasts = [r for r in rows('extremes') if r['F2']==z and r['j']!='0']
        assert len(contrasts)==9360 and all(r['held1']<=r['held2'] for r in contrasts)
        assert (held,static,sum(r['held1']!=r['held2'] for r in contrasts))==expected

    moving = list(rows('ring_moving'))
    assert len(moving)==10080
    assert sum(r['switches']=='0' for r in moving)==4427
    assert sum(r['switches']=='2' for r in moving)==2049
    for a,b,c in zip(moving,rows('ring_parallel'),rows('ring_empty'),strict=True):
        assert a['first']==b['first']
        assert b['switches'] in ('0','2') and c['switches']=='0'
        assert b['bearing']==c['bearing']
    for f,expected in zip('012',[(3888,8370,10974,96),(10368,3672,9288,0),(16848,0,3936,2544)]):
        tally = Counter()
        for r in rows('orders'):
            if r['F2']==f:
                tally[r['result']] += int(r['count'])
        assert tuple(tally[label] for label in ('idle','all','partial','miss'))==expected
    diff = Counter()
    for r in rows('longer'):
        if 'idle' not in (r['before'],r['after']):
            net = int(r['after']=='all')-int(r['before']=='all')
            diff[r['F2'],net] += int(r['count'])
    assert [(diff[f,1],diff[f,-1]) for f in '012']==[(1314,219),(56,196),(0,0)]
    cycle = Counter()
    for r in rows('cycles'):
        assert r['before']==r['constant']==r['together']=='0231'
        cycle[r['final']] += int(r['count'])
    assert cycle=={'0231':1728,'0123':888,'0321':832,'0312':8}
    print('registered contrasts and balances verified',flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions for verification.')
    os.chdir(Path(__file__).resolve().parent)
    before = inventory()
    print('inventory',len(before),'files',flush=True)
    import first, friction, ring, orders, shelf, figures, independent
    rebuilt = set()
    for program in (first,friction,ring,orders,shelf,figures):
        bundle = program.build()
        for name,data in bundle.items():
            assert name not in rebuilt and data==Path(name).read_bytes(),name
            rebuilt.add(name)
        print('recreated',program.__name__,len(bundle),flush=True)
        del bundle
    assert rebuilt=={p for p in before if p.endswith(('.csv','.svg'))}
    assert Counter(Path(p).suffix for p in rebuilt)=={'.csv':44,'.svg':3}
    totals()
    independent.check()
    assert before==snapshot()
    print('PASS | 44 tables and 3 figures | independent mechanics | files unchanged')


if __name__ == '__main__':
    main()
