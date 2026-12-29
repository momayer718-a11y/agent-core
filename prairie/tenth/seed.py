"""Distinct sources at every step of the two-cart study. Incidence counts can overlap."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import scan
from test import PARTS
from world import ROOT, read, emit

LABELS=scan.CELLS.split()[2:]
HEADER='unit start count '+' '.join(LABELS)


def collect(compile_again):
    rows=[]
    with TemporaryDirectory() as tmp:
        if compile_again:
            exe=Path(tmp)/'incidence'
            subprocess.run(['c++','-O3','-std=c++17',str(ROOT/'seed.cpp'),'-o',exe],check=True)
        for i,seeds in enumerate([scan.POPULATION,*PARTS]):
            summary,details=('test.csv',f'part{i-1}.csv') if i else ('grid.csv','route.csv')
            contrasts=list(read(details))
            if compile_again:
                inputs=''.join(' '.join(map(str,[s,a,b,*p]))+'\n'
                               for s in seeds for a,b,p in [scan.draw(s)])
                raw=subprocess.check_output([exe],input=inputs,text=True)
                groups=[]
                records=[]
                for line in raw.splitlines():
                    tag,*v=line.split()
                    if tag=='S':
                        groups.append(tuple(map(int,v)))
                    else:
                        assert tag=='R'
                        records.append(tuple(map(int,v)))
                assert sorted(records)==[tuple(map(int,r.values())) for r in contrasts]
                assert len(groups)==2
            else:
                groups=[tuple(int(v)for k,v in row.items() if k!='unit')
                        for row in read('seed.csv') if int(row['start'])==seeds.start]
            items=[r for r in read(summary) if int(r['start']) in seeds]
            assert len(items)==320 and groups[0]==(seeds.start,len(seeds),
                        *(sum(int(r[k]) for r in items) for k in LABELS))
            assert groups[1][:2]==(seeds.start,len(seeds))
            entries=dict(zip(LABELS,groups[1][2:],strict=True))
            assert entries['starts']==len(seeds)
            assert all(0<=b<=min(a,len(seeds)) for a,b in zip(groups[0][2:],groups[1][2:]))
            def distinct(test):
                return len({r['seed'] for r in contrasts if test(r)})
            assert entries['changed']==distinct(lambda v:True)
            assert entries['robust']==distinct(lambda v:v['weak']=='0')
            assert entries['matched']==distinct(lambda v:int(v['pairs']))
            assert entries['some']==distinct(lambda v:int(v['safe']))
            assert entries['all']==distinct(lambda v:int(v['safe']) and v['weak']=='0')
            assert entries['budget']==distinct(lambda v:int(v['safe']) and v['weak']=='0'
                                              and v['budget']=='1')
            rows.extend([(unit,*r) for unit,r in zip(['events','boards'],groups,strict=True)])
            print('Distinct source check',seeds.start,entries['all'],flush=True)
    return rows


if __name__=='__main__':
    emit('seed.csv',HEADER,collect(True),'--write' in sys.argv)
    print({k:sum(int(r[k]) for r in read('seed.csv') if r['unit']=='boards'
                 and int(r['start'])>=1200000) for k in LABELS})
