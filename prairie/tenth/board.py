"""The registered unseen single-mirror sample. source.cpp is stage nine's filter, unchanged."""
import sys
from collections import Counter
import hashlib
import subprocess
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from world import ROOT, boards, canonical, contact, emit, fault, follow, read, step
from mirror import EVENT, SITES, drifts, one, pivot, start
from panel import PANEL
from repeat import endpoint

SEEDS=range(2100000,2231072)
START='life seed eligible kept active strong every unknown rings'
TRACE=EVENT+' destination third blind'
PRIOR='02bebe49135f63f350e50a35e14283b719a3d2537ba869c5fadea11ff698d7f9'


def at_random(seed):
    return Random(int(seed)+10000000).randrange(36)


def material(write=False):
    assert hashlib.sha256((ROOT/'source.cpp').read_bytes()).hexdigest()==PRIOR
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/'filter'
        subprocess.run(['c++','-std=c++17','-O3',str(ROOT/'source.cpp'),'-o',exe],check=True)
        inputs=''.join(f'{s} {a} {b} 28\n' for s in SEEDS for a,b in [boards(s)])
        result=subprocess.check_output([exe],input=inputs,text=True)
    counts,projected=[],[]
    for line in result.splitlines():
        flag,*items=line.split()
        life,seed,*rest=map(int,items)
        assert life==28
        if flag=='S':
            assert seed==SEEDS[len(counts)]
            counts.append((life,seed,*rest))
        else:
            assert flag=='C' and counts[-1][1]==seed
            t,mult,a,b,n,p=rest
            _,initial=contact(seed,life,a,b,n,t)
            pre,tail=follow(initial,life)
            assert len(tail)==p and all(s[2][t] for s in pre+tail)
            ring=canonical(tail)
            js=[j for j,s in enumerate(ring) if step(s,life)[1]==t]
            projected.append((3,life,len(projected)+1,seed,*rest,'.'.join(map(str,js)),0))
    assert len(counts)==len(SEEDS) and sum(r[-1] for r in counts)==len(projected)
    assert sum(r[5] for r in projected)==sum(r[6] for r in counts)
    print('Strict circles',len(projected),'censored',sum(r[7] for r in counts),flush=True)
    emit('start0.csv',START,counts[:65536],write)
    emit('start1.csv',START,counts[65536:],write)
    emit('board.csv',PANEL,projected,write)


def augment(r,d):
    tile=int(d[7])
    selected=int(at_random(r['seed'])==tile)
    if int(d[13]):
        return (*d,'-',-2,selected)
    life, t, ring,_=start(r)
    j=int(d[5])
    base=ring[j:]+ring[:j]
    f=pivot(1<<tile)
    original=fault(base[0],life,t,f)
    assert endpoint(base,original)=='B'
    b=drifts(base,original[2],original[1])[1]
    second=fault(b,life,t,f)
    assert second[0][-1]==int(d[18])
    end=endpoint(base,second)
    third=-2
    if end in ('A','B'):
        x=drifts(base,second[2],second[1])[1]
        y=fault(x,life,t,f)
        assert y==(original if end=='A' else second)
        third=y[0][-1]
    return (*d,end,third,selected)


def compute(write=False):
    rows,details=[],[]
    for r in read('board.csv'):
        points,local=one(r)
        rows.extend(points)
        details.extend(augment(r,d) for d in local)
    emit('bench.csv',SITES,rows,write)
    emit('episodes.csv',TRACE,details,write)
    for blind in [False,True]:
        c=Counter(u[-1][at_random(u[3])] for u in rows) if blind else Counter(''.join(u[-1]for u in rows))
        q=[r for r in details if not r[13] and (not blind or r[-1])]
        print('Preselected one' if blind else 'Every position',c)
        print('Matched:',len(q),Counter((r[-4],r[-3])for r in q))
        for label in ('faster','slower'):
            positive=[r for r in q if r[-4]==label and r[-3]=='B']
            print(label,'repeatable',len(positive),'boards',len({v[3] for v in positive}),positive[:1])


if __name__=='__main__':
    write='--write' in sys.argv
    if write or '--full' in sys.argv:
        material(write)
    compute(write)
