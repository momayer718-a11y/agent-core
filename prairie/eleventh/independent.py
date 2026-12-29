"""Check a second implementation of the whole local census against the primary tables."""
from collections import Counter
from sweep import batches
from world import read,table


def audit(write=False):
    expected={}
    for f,fields in [('start0','starts censored all_seen'),('start1','eligible single double')]:
        for row in read(f+'.csv'):
            t=int(row['n']),int(row['low'])
            expected.setdefault(t,Counter()).update({k:int(row[k]) for k in fields.split()})
    idx={tuple(v[:4]):tuple(v[4:22]) for u in read('balance.csv') if u['k']!='0'
         for v in [list(map(int,u.values()))]}
    strong={(int(v['n']),int(v['id']),int(v['draw']),int(v['life']),int(v['a']),
             int(v['phase']),int(v['k']),int(v['b']),int(v['b_final']),int(v['a_final']),
             int(v['level']=='5'),int(v['b_off']))
            for v in read('witness.csv') if int(v['level'])>=4}
    assert len(strong)==3598
    verified=[]
    for n,lo,lines in batches('independent.cpp'):
        keep=seen=layers=0
        for row in lines:
            label,*nums=row.split()
            v=tuple(map(int,nums))
            if label=='T':
                assert idx.pop(v[:4])==v[4:], (v,lo)
                layers+=1
            elif label=='V':
                strong.remove(v)
                seen+=1
            else:
                assert label=='I'
                counts=expected.pop(v[:2])
                assert v[2:]==tuple(counts[k] for k in 'starts censored all_seen eligible single double'.split())
                keep+=1
        assert keep==4 and layers==32
        verified.append((n,lo,keep,layers,seen))
        print(n,lo,layers,seen,flush=True)
    assert not strong and not idx and not expected
    table('independent.csv','n low initial_blocks outcome_blocks identified',verified,write)
    print('All full-board counts, 1024 outcome blocks and 3598 persistent contrasts agree.')


if __name__=='__main__':
    import sys
    audit('--write' in sys.argv)
