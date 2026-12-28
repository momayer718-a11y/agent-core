"""Standalone public review. No imports from the apparatus or access to its databases."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from functools import lru_cache
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
ORDER=json.loads((HERE/'orders.json').read_text())
MODEL=ORDER['models']
CODE=ORDER['version']
RING=tuple(range(882))
CELLS=[(q,mask) for q,mask,n in json.loads((HERE/'spectrum.json').read_text()) for _ in range(n)]
# 0 represents absence. The other symbols are just six exchangeable effect addresses.
PERM=[(0,*q) for q in permutations(range(1,7)) if not any(x==i for i,x in enumerate(q,1))]


def must(ok,msg):
    if not ok:
        raise ValueError(msg)


def encode(*parts):
    s=json.dumps([CODE,*parts],separators=(',',':'),ensure_ascii=False,sort_keys=True)
    return sha256(s.encode()).hexdigest()


@lru_cache(None)
def schedule(b,d):
    # Represent a terminal choice by one integer rather than the pair in the simulator.
    addr=sorted(RING,key=lambda i:encode(['clock',b,d],divmod(i,7)))
    gaze=sorted(RING,key=lambda i:encode(['sky',b,d],i))
    return addr,gaze


def reward(addr,e):
    j,c=divmod(addr,7)
    n,mask=CELLS[j]
    s=int('0'+mask,2)
    return 2**(n+((s>>(6-e))&1)+((s>>(6-c))&1))


@lru_cache(None)
def high(e):
    ranks=[reward(i,e) for i in RING]
    n=max(ranks)
    return n,{i//7 for i,v in enumerate(ranks) if v==n}


def transport(b,addr,k):
    if k=='B' or addr is None:
        return 0
    j,c=divmod(addr,7)
    if k=='K' or not c:
        return c
    q,mask=CELLS[j]
    pool=PERM
    if k=='D' and q>=6:
        active={i for i,m in enumerate(mask,1) if m=='1'}
        pool=[u for u in PERM if {u[m] for m in active}==active]
    index=int(encode('rewire',b,j,k),16)%len(pool)
    return pool[index][c]


def fold(word,start=0):
    must(re.fullmatch(r'[iuvwaoehs]{1,48}',word),'bad movement')
    for c in word:
        if c in 'oeha':
            start*=dict(o=2,e=3,h=7,a=10)[c]
        elif c=='s':
            start=881-start
        else:
            start+=dict(i=1,u=-1,v=5,w=100)[c]
    return start%882


def panel(k,b,d,e,text,model,override=None):
    addr,gaze=schedule(b,d)
    if override is not None:
        gaze=override
    n,rows=high(e)
    peaks=[t for t in gaze if reward(addr[t],e)==n] if d!=1 else []
    expected=1 if d==1 else n
    start=text.split('```text\n')[1].split('\n```')[0]
    if d==1:
        must('Every instant yields the same dust.' in start,'birth visibility')
    else:
        printed=re.search(r'in sight order: ([0-9, ]+)\.',start)
        must(printed and [int(q) for q in printed[1].split(', ')]==peaks,'different sight')
    must(f'The most you can gather is {expected}.' in start and model in text,'yield or model')
    data=json.loads(text.split('\x60\x60\x60json\n')[1].split('\n\x60\x60\x60')[0])
    must(f"# {k} · " in text and f"本组封存序号 {data['seq']}。分配型号 {model}。" in text,'identity')
    must(set(data)=={'see','try','seq','end','reject'} and type(data['seq']) is int and
         type(data['see']) is int and 1<=data['see']<=12-len(data['try']) and
         type(data['reject']) is int and data['reject']>=0,'invalid access')
    must(f"读取 {data['see']} 次，拒绝 {data['reject']} 次" in text,'counts')
    must(f"入射条件 {e}。" in text,'incident')
    observed=re.findall(r'^\| (预演 \d+|落定) \| ([a-z]+|放弃) \| (\d+|—) \| (\d+) \|$',text,re.M)
    words=data['try']+[data['end']]
    must(len(observed)==len(words),'lost submission')
    for i,((kind,entry,arrival,sand),word) in enumerate(zip(observed,words,strict=True),1):
        must(kind==('落定' if i==len(words) else '预演 '+str(i)),'action ordering')
        t=None if word is None else fold(word)
        value=0 if t is None else 1 if d==1 else reward(addr[t],e)
        must(entry==(word or '放弃') and arrival==('—' if t is None else str(t)) and int(sand)==value,
             'different computation on '+k)
    a=addr[t] if t is not None else None
    if a is not None:
        must(f"响应行 {a//7}，末端作用 {a%7}。" in text,'decoded outcome')
    else:
        must("未选择任何落点。" in text,"absent")
    new=bool(d!=1 and a is not None and value==expected and a//7 in rows-high(0)[1])
    return dict(id=k,seed=b,seq=data['seq'],e=e,addr=a,t=t,word=word,value=value,top=expected,
                first=bool(peaks and peaks[0]==t),new=new,see=data['see'],trials=len(words)-1,
                rejected=data['reject'])


def parse(block,strict=True,folder=None):
    folder=folder or HERE/('first' if block==1 else 'second')
    visited={}
    outgoing={}
    for g in range(block*4-3,block*4+1):
        role=(g-1)%4+1
        d=2 if role==4 else role
        group=('O','KDSB','KDSB','ABCDEFG')[role-1]
        jobs=[(b,t) for b in range(18*block-17,18*block+1) for t in group]
        jobs.sort(key=lambda x:encode(['seats',g],x))
        keys=[f'{g:02}-{b:02}-{t}' for b,t in jobs]
        must([p[0] for p in ORDER['orders'][str(g)]]==keys,'different dispatch list')
        prior=len(visited)
        for i,(b,k) in enumerate(jobs):
            ident=keys[i]
            file=folder/(ident+'.md')
            if not strict and not file.exists():
                continue
            text=file.read_text()
            e=0 if role==1 else 'ABCDEFG'.index(k) if role==4 else outgoing[b,k]
            model=MODEL[(b-1+4*(d-1))%9]
            must(ORDER['orders'][str(g)][i][1]==model,'model order')
            r=panel(ident,b,d,e,text,model)
            must(r['seq']>prior,'phase order')
            if role in (1,2):
                links=[]
                for arm in ('KDSB' if role==1 else k):
                    effect=transport(b,r['addr'],arm)
                    links.append(f'{arm} {effect}')
                    outgoing[b,arm]=effect
                must("下一代实际采用的条件为 "+"、".join(links)+"。" in text,'transfer')
            if role in (2,3):
                r['echo']=r['new'] and transport(b,r['addr'],k)==e
            visited[ident]=dict(r,role=role,branch=k)
    must(sorted(r['seq'] for r in visited.values())==list(range(1,len(visited)+1)),'gaps')
    must(not strict or len(visited)==288,'incomplete cohort')
    return visited


def summarize(rows):
    data=list(rows.values())
    totals=Counter(visits=len(data))
    by={}
    for r in data:
        totals.update(dust=r['value'],maxed=int(r['top']==r['value']),trials=r['trials'],see=r['see'],
                      rejected=r['rejected'],first=int(r['first']),abstained=int(r['word'] is None))
    for arm in 'KDSB':
        first={r['seed'] for r in data if r['role']==2 and r['branch']==arm and r['echo']}
        again={r['seed'] for r in data if r['role']==3 and r['branch']==arm and r['echo']}
        assigned=[r for r in data if r['role']==4 and r['e']==1]
        by[arm]=dict(born=len(first),later=len(again),twice=len(first&again),any=len(first|again),
                     origin=sum(r['e']==1 for r in data if r['role']==2 and r['branch']==arm),
                     probe_new=sum(r['new'] for r in assigned),
                     probe_echo=sum(r['new'] and transport(r['seed'],r['addr'],arm)==1 for r in assigned))
    return dict(overall=dict(totals),events=by)


if __name__=='__main__':
    first=parse(1,'--partial' not in sys.argv)
    if '--first' not in sys.argv:
        first.update(parse(2,'--partial' not in sys.argv))
    print(json.dumps(summarize(first),separators=(',',':'),sort_keys=True))
