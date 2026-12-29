"""Generate the full sample and preserve every novel new circle after a real break."""
from collections import Counter
from pathlib import Path
from random import Random
from world import ROOT, emit
import subprocess
import sys
import tempfile

CELLS = ('life start starts unknown_start candidate unknown_edge linked double solo held dry '
         'unknown_fault failed restored novel old changed robust matched some all budget same')
DETAIL = ('life seed draw target phase owner start period dry wet stable novel entry newperiod '
          'old_count new_count weak pairs safe same first good both budget')
POPULATION=range(900000,965536)


def draw(seed):
    r=Random(seed)
    return r.getrandbits(36), r.getrandbits(36), r.sample(range(144*144),8)


def compile_for(tmp):
    exe=Path(tmp)/'pair'
    subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra',str(ROOT/'screen.cpp'),'-o',exe],check=True)
    return exe


def run(exe,seeds):
    inputs=''.join(' '.join(map(str,[s,a,b,*p]))+'\n' for s in seeds for a,b,p in [draw(s)])
    text=subprocess.check_output([exe],input=inputs,text=True)
    counts,details=[],[]
    for line in text.splitlines():
        flag,*nums=line.split()
        row=tuple(map(int,nums))
        if flag=='C':
            assert len(row)==len(CELLS.split()) and row[2]==8192
            counts.append(row)
        else:
            assert flag=='R' and len(row)==len(DETAIL.split())
            details.append(row)
    assert len(counts)*1024==5*len(seeds)
    summary=Counter()
    for row in counts:
        u=dict(zip(CELLS.split(),row,strict=True))
        assert u['held']+u['dry']==u['solo']
        assert u['dry']==u['restored']+u['failed']+u['unknown_fault']
        assert u['novel']==u['old']+u['changed']
        summary.update(u)
    assert len(details)==summary['changed']
    print({k:v for k,v in summary.items() if k not in ('life','start')},flush=True)
    return sorted(counts),sorted(details)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        c,d=run(compile_for(tmp),POPULATION)
    emit('grid.csv',CELLS,c,sys.argv[1:]==['--write'])
    emit('route.csv',DETAIL,d,sys.argv[1:]==['--write'])
