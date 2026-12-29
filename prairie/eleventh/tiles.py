"""Generate the local cohort up to and including contact, without inspecting its future."""
from pathlib import Path
from random import Random
import sys, tempfile, subprocess
from collections import Counter
from world import ROOT, table

STATS = ('lower life starts censored continuous cut_unknown eligible double single held '
         'dry dry_unknown never wet candidates causal aided absent opposite')
CASES = 'board draw life phase prefix period dry wet helpers new'
LIVES = (4,6,8,10,12)


def starts(n):
    return Random(5200000+n).sample(range(4096),2)


def generate(write=False):
    summary, examples = [], []
    t = Counter()
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d)/'tiles'
        subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra',str(ROOT/'tiles.cpp'),'-o',exe], check=True)
        for low in range(0,65536,4096):
            data = ''.join('%s %s %s\n'%(n,*starts(n)) for n in range(low,low+4096))
            raw = subprocess.check_output([exe],input=data,text=True)
            for line in raw.splitlines():
                tag,*fields = line.split()
                v = tuple(map(int,fields))
                if tag == 'S':
                    u = dict(zip(STATS.split(),v,strict=True))
                    assert v[:3] == (len(summary)//5*1024,LIVES[len(summary)%5],2048)
                    assert u['single']==u['held']+u['dry']
                    assert u['dry']==u['dry_unknown']+u['never']+u['wet']
                    t.update(u)
                    summary.append(v)
                else:
                    assert tag=='E' and low<=v[0]<low+4096
                    examples.append(v)
            print(low,len(examples),flush=True)
    assert len(summary)==320 and t['aided']==len(examples)
    assert t['causal']==sum(v[-2].bit_count() for v in examples)
    assert t['absent']==sum(v[-1].bit_count() for v in examples)
    table('local.csv', STATS,summary,write)
    table('turn.csv', CASES,examples,write)
    print(t)


if __name__=='__main__':
    generate('--write' in sys.argv)
