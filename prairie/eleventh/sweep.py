"""The larger, co-located cohort with a single mirror per site."""
from pathlib import Path
from random import Random
import subprocess, sys, tempfile
from collections import Counter
from world import ROOT, table

INITIAL = 'n low life starts censored all_seen'
BLOCK = ('n low life nonzero considered continuous cut_unknown eligible double single held '
         'dry dry_unknown never wet candidates aided causal first_ever')
EVENT = 'n id draw life a phase prefix period dry wet rescued unseen'
LIVES = (6,8,10,12,14,16)


def feed(n,i):
    r = Random(6000000+100000*n+i)
    return r.getrandbits(n*n), r.sample(range((4*n*n)**2),2)


def batches(cpp='sweep.cpp', generate=feed, sizes=(5,6), count=65536):
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d)/'screen'
        subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra',str(ROOT/cpp),'-o',exe],check=True)
        for n in sizes:
            for low in range(0,count,4096):
                request = ''.join(' '.join(map(str,[n,i,m,*p]))+'\n'
                                  for i in range(low,low+4096) for m,p in [generate(n,i)])
                raw = subprocess.check_output([exe],input=request,text=True)
                yield n,low,raw.splitlines()


def run(write=False):
    starts, blocks, events = [],[],[]
    seen = Counter()
    t = Counter()
    for n,low,lines in batches():
        for s in lines:
            label,*items = s.split()
            v = tuple(map(int,items))
            assert v[0]==n and low<=v[1]<low+4096
            if label=='I':
                assert v[3]==2048
                assert v[:3]==(5+len(starts)//384,(len(starts)//6%64)*1024,LIVES[len(starts)%6])
                starts.append(v)
            elif label=='S':
                z = dict(zip(BLOCK.split(),v,strict=True))
                assert v[:3]==starts[-1][:3] and v[3]==len(blocks)%2
                assert z['considered']==(starts[-1][3]-sum(starts[-1][4:]))*(n*n-1 if v[3] else 1)
                assert z['single']==z['dry']+z['held']
                assert z['dry']==z['wet']+z['dry_unknown']+z['never']
                assert z['aided']==seen[v[:4]]
                blocks.append(v)
                t.update(z)
            else:
                assert label=='E' and v[-2]>0 and v[-2]&v[-1]==v[-1]
                events.append(v)
                seen[n,v[1]//1024*1024,v[3],int(v[4]!=0)] += 1
        print(n,low,len(events),flush=True)
    assert len(starts)==768 and len(blocks)==1536
    assert t['causal']==sum(v[-2].bit_count() for v in events)
    assert t['first_ever']==sum(v[-1].bit_count() for v in events)
    table('start0.csv',INITIAL,starts,write)
    table('start1.csv',BLOCK,blocks,write)
    table('wave.csv',EVENT,events,write)
    print('initial counts',tuple(map(sum,list(zip(*starts))[3:])))
    print(t)


if __name__=='__main__':
    run('--write' in sys.argv)
