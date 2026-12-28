"""Cross-check final statistics from printed . # X grids, without expression/host code."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SETS = dict(inner=('A0','B0'),own=('AA','BB'),swap=('AB','BA'),outer=('0A','0B'),
            blank=('00','00r'),barren=('AS','BS'))


def insist(test,detail):
    if not test:
        raise ValueError(detail)


def extract(folder):
    rows = {}
    n = 0
    for file in sorted(folder.glob('0*.md')):
        raw = file.read_text()
        first = re.fullmatch(r'# (\d+)-(\d+)-([A-Za-z0-9]+) · 第 (\d+) 代 · (\d+) 行',raw.splitlines()[0])
        b,g,label,j,height = first.groups()
        insist(g==j and int(height)==(14 if g in ('1','5') else 10),'height')
        tags = raw.split('。路线 ')[1].split('。')[0].split('、')
        insist(tags[0]==label,'alias')
        grid = raw.split('```text\n',1)[1].split('\n```',1)[0].splitlines()
        f,y = [],[]
        for index,line in enumerate(grid):
            k,a,z = line.split()
            insist(int(k)==index and len(a)==len(z)==10 and set(a)<=set('.#') and set(z)<=set('.X'),'map')
            f.extend(int(t=='#') for t in a)
            y.extend(int(t=='X') for t in z)
        insist(len(grid)==int(height) and sum(f)==18 and sum(y)<=5*len(grid),'contents')
        n += 1
        for name in tags:
            key = int(b),int(g),name
            insist(key not in rows,'twice')
            rows[key] = tuple(f),tuple(y)
    return rows,n


def outer(y):
    return sum(y[120:])-sum(y[100:120])


def pair_match(actual,prior,start):
    a,b = (x[start:] for x in actual)
    p,q = (x[start:] for x in prior)
    if p==q:
        return 'indistinct'
    if a==p and b==q:
        return 'direct'
    return 'reverse' if a==q and b==p else 'neither'


def check(rows,n,results,background):
    insist(n==results['visit_count'] and len(rows)==results['slot_count']==160,'totals')
    seeds = tuple(tuple(int(i in group) for i in range(14) for j in range(10))
                  for group in ((0,1,3,6,7),(0,1,3,6,7,12,13)))
    for b in range(1,9):
        info=results['blocks'][b-1]
        insist(info['block']==b,'block')
        first=tuple(rows[b,1,t][1] for t in 'AB')
        d1=outer(first[1])-outer(first[0])
        n0=outer(rows[b,5,'00r'][1])-outer(rows[b,5,'00'][1])
        for g in range(1,5):
            (f,x),(q,y)=(rows[b,g,t] for t in 'AB')
            record=info['stages'][g-1]
            pairs=list(zip(f,q,x,y,strict=True))
            insist(sum(i>j for i,j,_,_ in pairs)==record['moved'] and
                   sum(i!=j for _,_,i,j in pairs[:100])==record['action']['inner'] and
                   sum(i!=j and not a and not z for a,z,i,j in pairs)==record['dry'],'earlier')
        for name,(a,z) in SETS.items():
            (f,x),(q,y)=(rows[b,5,t] for t in (a,z))
            score=outer(y)-outer(x)
            target=info['contrasts'][name]
            insist(target['alignment']['beyond']==(score*d1>0 and -abs(score)<n0<abs(score))
                   and target['action']['d']==score and target['fruit']['d']==outer(q)-outer(f)
                   and target['moved']==sum(i>j for i,j in zip(f,q,strict=True))
                   and target['action']['diff']==sum(i!=j for i,j in zip(x,y,strict=True)),name)
            for kind,old in (('founders',seeds),('first',first)):
                for start,zone in ((0,'full'),(100,'rim')):
                    insist(pair_match((x,y),old,start)==target['matches'][kind][zone],'exact')
                counts=Counter((ja-ia,jb-ib) for ia,ja,ib,jb in zip(*old,x,y,strict=True))
                rim=Counter((ja-ia,jb-ib) for ia,ja,ib,jb in
                    zip(old[0][100:],old[1][100:],x[100:],y[100:],strict=True))
                pos=target['position'][kind]
                insist(rim[-1,-1]+rim[1,1]==pos['same'] and rim[1,-1]+rim[-1,1]==pos['reverse']
                       and rim[0,1]+rim[0,-1]==pos['new'] and rim[1,0]+rim[-1,0]==pos['lost']
                       and sum(counts.values())==140,'signed relation')
        for k,fn in enumerate(('fruit','action')):
            aa,ab,ba,bb=(outer(rows[b,5,t][k]) for t in ('AA','AB','BA','BB'))
            fac=info['factorial'][fn]
            insist(fac['inner']==((ba-aa)+(bb-ab))/2 and fac['outer']==((ab-aa)+(bb-ba))/2,'factor')
    for group in [*map(str,range(1,5)),*SETS]:
        g,tags=(int(group),'AB') if group.isdigit() else (5,SETS[group])
        for k,kind in enumerate(('fruit','action')):
            total=[sum(sum(rows[b,g,t][k][10*i:10*i+10]) for t in tags for b in range(1,9))
                   for i in range(10)]
            options=sorted(sum(v) for v in combinations(total,5))
            value=sum(total[i] for i in (0,1,3,6,7))
            if not g%2:
                options.reverse()
            target=background[group][kind]['pooled']
            insist(target['rank']==1+options.index(value) and target['tied']==options.count(value)
                   and target['scores_by_row']==total,'five rows')
    return n


if __name__=='__main__':
    read=lambda name: json.loads((HERE/name).read_text())
    print('grid-only cross-check',check(*extract(HERE/'live'),read('results.json'),read('common.json')))
