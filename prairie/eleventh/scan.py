"""Select from the prefix only. Stage ten randomization with fresh board seeds."""
import csv
import sys
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from world import ROOT, board, table

COUNT = ('life lower starts unknown_start candidates unknown_edge linked double solo held dry '
         'unknown_wet still_dry wet side spells events helpers fresh')
EVENT = 'seed draw life target phase owner start period dry wet spells essential fresh'
FIRST, LAST = 3100000, 3231072
LIVES = [16,20,24,28,32]


def batches(start=FIRST, stop=LAST, src='screen.cpp'):
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d)/'pairs'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-O3',str(ROOT/src),'-o',exe],check=True)
        for low in range(start,stop,4096):
            seeds = range(low, min(stop, low+4096))
            text = ''.join(' '.join(map(str,[k,*m,*p]))+'\n' for k in seeds for m,p in [board(k)])
            ans = subprocess.check_output([exe],input=text,text=True)
            yield low, ans.splitlines()


def run(write=False):
    counts = []
    by_block = Counter()
    chunks = [[] for _ in range(8)]
    for low, lines in batches():
        for s in lines:
            flag, *digits = s.split()
            v = tuple(map(int,digits))
            if flag == 'C':
                d = dict(zip(COUNT.split(),v,strict=True))
                assert d['starts'] == 8192
                assert d['solo'] == d['held']+d['dry']
                assert d['dry'] == d['wet']+d['still_dry']+d['unknown_wet']
                assert d['wet'] >= d['side'] >= d['events']
                assert d['spells'] >= d['helpers'] >= d['events']
                assert v[:2] == (LIVES[len(counts)%5],FIRST+1024*(len(counts)//5))
                assert by_block[v[:2]] == d['events']
                counts.append(v)
            else:
                assert flag == 'E' and 0 < v[-2] < 64
                assert low <= v[0] < low+4096 and v[-2] & v[-3] == v[-2]
                offset = v[0]-FIRST
                by_block[v[2],FIRST+(offset//1024)*1024] += 1
                chunks[offset//16384].append(v)
        print(low, sum(by_block.values()), flush=True)
    assert len(counts) == 640
    table('grid.csv',COUNT,counts,write)
    for i, rows in enumerate(chunks):
        table('part%d.csv'%i,EVENT,rows,write)
    print(dict(zip(COUNT.split()[2:],map(sum, list(zip(*counts))[2:]))))


if __name__ == '__main__':
    run('--write' in sys.argv)
