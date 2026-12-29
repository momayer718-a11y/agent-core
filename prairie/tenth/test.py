"""Locked replication of two fixed carts. Keep all changed circles, including failures."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from world import read, emit
from audit import check, rebuild
from scan import compile_for, run, CELLS, DETAIL
import sys

PARTS = tuple(range(1200000+k*65536,1200000+(k+1)*65536) for k in range(8))
RESOURCE = ('life seed draw target phase owner newphase before after a0 b0 a1 b1 old_days new_days '
            'pens dates each matching_both')


def split(path):
    return tuple(sum(who in owners for j,owners,*_ in path) for who in (0,1))


def review(raw):
    data=[]
    for v in raw:
        if v['weak']!='0' or v['safe']=='0':
            continue
        u,f,old,new,before,after=rebuild(v)
        a,b=split(before)
        c,d=split(after)
        p,q=len(old),len(new)
        expense=(c+d)*p<=(a+b)*q
        useful=len(after)*p<=len(before)*q
        separate=c*p<=a*q and d*p<=b*q
        assert int(expense)==u['budget']
        j=u['good']
        data.append((*(u[k] for k in 'life seed draw target phase owner'.split()),j,p,q,a,b,c,d,
                    len(before),len(after),int(expense),int(useful),int(separate),int(u['same']>0)))
    return sorted(data)


def tally(records,counts):
    rows=sorted(records)
    preds={'robust':lambda v:True,'pens':lambda v:v[-4],
           'pens+dates':lambda v:v[-4] and v[-3],
           'each':lambda v:v[-2],'pens+both poses':lambda v:v[-4] and v[-1],
           'pens+dates+each+both poses':lambda v:all(v[-4:])}
    print('totals',dict(counts))
    for name,p in preds.items():
        selected=[v for v in rows if p(v)]
        print(name,len(selected),len({v[1] for v in selected}),selected[:1])
    assert counts['all']==len(rows) and counts['budget']==sum(v[-4] for v in rows)


def main(build=False,write=False,full=False):
    counts=Counter()
    ledgers,summary=[],[]
    with TemporaryDirectory() as tmp:
        exe=compile_for(tmp) if build else None
        for k,seeds in enumerate(PARTS):
            print('segment',k,flush=True)
            name=f'part{k}.csv'
            if build:
                cells,detail=run(exe,seeds)
                emit(name,DETAIL,detail,write)
            else:
                cells=[tuple(map(int,r.values())) for r in read('test.csv')
                       if int(r['start']) in seeds]
            rows=list(read(name))
            assert len(cells)==320 and len(rows)==sum(r[16] for r in cells)
            for r in cells:
                assert r[0] in (16,20,24,28,32) and r[1] in seeds
                counts.update(dict(zip(CELLS.split()[2:],r[2:],strict=True)))
            ledgers.extend(cells)
            assert all(int(r['seed']) in seeds for r in rows)
            check(rows,full)
            summary.extend(review(rows))
    emit('test.csv',CELLS,ledgers,write)
    emit('risk.csv',RESOURCE,sorted(summary),write)
    tally(summary,counts)


if __name__=='__main__':
    main(build='--write' in sys.argv or '--full' in sys.argv,write='--write' in sys.argv,
         full='--full' in sys.argv)
