"""All four outage lengths on the same cohort. Uses C++17 with exact state equality."""
import sys
from collections import Counter
from sweep import batches
from world import table, read

LAYER = ('n low life nonzero k cases no_contact pending_before pending_after recovered '
         'new_spells read_spells with_aid needed first_time after_last both_checks')
COUNTS = ('n low k zero_only total chance saved lost both longer sooner tied unclear joint '
          'unknown_cut r1 r2 r3 r4 r5 intermittent absent a_kept_b_lost unknown_test '
          'boards1 boards2 boards3 boards4 boards5 boards_saved boards_lost')
EXAMPLE = ('n id draw life a phase prefix period dry k last wet b first_time late writer gap reader '
           'b_on b_off ab ba aside a_other b_other a_final b_final flag level')
KS = (2,3,4,8)


def summarize(rows, zero=False):
    z = {k:Counter() for k in (*KS,0)}
    for v in rows:
        if v[3]!=int(zero):
            continue
        u = dict(zip(COUNTS.split()[4:],v[4:],strict=True))
        assert u['total']==sum(u[m] for m in 'saved lost both longer sooner tied unclear'.split())
        assert u['saved']>=u['joint']>=u['r1']>=u['r2']>=u['r3']>=u['r4']>=u['r5']
        assert u['r4']==u['intermittent']+u['absent']
        z[v[2]].update(u)
    assert z[0]['total']==sum(z[k]['total'] for k in KS)
    return z


def generate(write=False):
    expected = {tuple(map(int,list(v.values())[:4])):int(v['dry']) for v in read('start1.csv')}
    layers, results, examples = [],[],[]
    seen = Counter()
    for n,low,lines in batches('delay.cpp'):
        for line in lines:
            tag,*fields = line.split()
            v = tuple(map(int,fields))
            assert v[0]==n and low<=v[1]<low+4096
            if tag=='T':
                q = dict(zip(LAYER.split(),v,strict=True))
                assert v[5] == expected[v[:4]]
                assert q['cases']==q['no_contact']+q['pending_before']+q['pending_after']+q['recovered']
                for l in [q['k'],0]:
                    seen[n,v[1],l,0] += q['needed']
                    if not v[3]:
                        seen[n,v[1],l,1] += q['needed']
                layers.append(v)
            elif tag=='P':
                assert seen[v[:4]] == v[4]
                results.append(v)
            else:
                assert tag=='Y' and v[-2] in (2,3) and v[11]>v[10]
                examples.append(v)
        print(n,low,len(examples),sum(r[4] for r in results if r[2:4]==(0,0)),flush=True)
    assert len(layers)==len(expected)*4==len(set(r[:5] for r in layers))
    assert len(results)==1280==len(set(r[:4] for r in results))
    table('delay.csv',LAYER,layers,write)
    table('balance.csv',COUNTS,results,write)
    table('witness.csv',EXAMPLE,examples,write)
    for k,q in summarize(results).items():
        print(k,q)
    print('Fixed target',summarize(results,True)[0])
    for k in (2,0):
        rows=[v for v in examples if k in (0,v[9])]
        print('Lead',k,min((v for v in rows if v[-2]==2),
                           key=lambda r:(-r[-1],r[9],*r[:6],r[12]),default=None))
    print('Harm',min((v for v in examples if v[-2]==3),
                     key=lambda r:(r[9],*r[:6],r[12]),default=None))


if __name__=='__main__':
    generate('--write' in sys.argv)
