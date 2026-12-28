"""Derive all six starts from each of eight observed parent states."""
import sys,json
from pathlib import Path
from hashlib import sha256
from itertools import combinations
from random import Random

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
sys.path.insert(0,str(PARENT))
from machine import (SEEDS,BLADES,DIES,SIZE,TOOLS,RING,ORDERS,V,apply,begin,
                     distance,empty,encode,lines,links,mapping,close,require,read_lines,verify)
from lineage import verify_batch,stage_locks
ARMS='KRXZLB'


def local(name):
    return [json.loads(s) for s in (HERE/name).read_text(encoding='utf-8').splitlines()]


def check_file(name,data):
    require((HERE/name).read_bytes()==data.encode('utf-8'),'changed '+name)


def schedule_free():
    order=[(s,g,a) for s in SEEDS for g in (2,3) for a in ARMS]
    Random(410806).shuffle(order)
    return order


def sources():
    for line in (HERE/'sources.txt').read_text().splitlines():
        digest,file=line.split()
        require(Path(file).name==file and sha256((PARENT/file).read_bytes()).hexdigest()==digest,
                'parent changed '+file)
    states,locks=verify_batch(read_lines('moves.jsonl'),read_lines('states.jsonl'),52)
    for g in (1,2,3,4):
        verify('lock%d.jsonl'%g,lines(stage_locks(states,g)))
    return states,locks


def cuts(r,lock):
    m=mapping(r['seed'])
    w=r['world']
    pos=w['pos']
    fresh=set(r['new'])
    old,=set(r['end']['right'])-fresh
    require(r['arm']=='D' and len(fresh)==3 and fresh==set(r['used_new']),'unqualified')
    for n in range(1,5):
        pool=[]
        for sites in combinations(sorted(set(pos.values())-{'x'}),n):
            if not any(pos[k] in sites for pair in fresh for k in pair):
                continue
            left=links(close(w,sites),m)
            if left['usable']:
                continue
            pool.append((len(fresh.intersection(left['right'])),left['h'],
                         sum(t in sites for t in pos.values()),''.join(sites),left['w'],left['same']))
        if pool:
            break
    k=min(pool)
    equal=[u for u in pool if u[1:3]+u[4:]==k[1:3]+k[4:]]
    rev=min(equal,key=lambda t:(-t[0],t[1],t[2],t[3]))
    require(k[3]==lock['D'] and len(equal)==4 and k[:3]==(0,1,6) and rev[:3]==(1,1,6),'cut')
    return k[3],rev[3],old


def opening_table():
    states,locks=sources()
    info={}
    for s in SEEDS:
        m=mapping(s)
        for g in (2,3):
            lock=locks[g,s]
            i=lock['parent']
            r=states[i-1]
            require((r['seed'],r['g'],r['arm'])==(s,g-1,'D'),'wrong parent')
            kcut,rcut,old=cuts(r,lock)
            k=close(r['world'],kcut)
            rev=close(r['world'],rcut)
            new,=links(rev,m)['right']
            require(links(k,m)['right']==[old] and new in r['new'],'survivors')
            p=rev['pos'].copy()
            p[old[1]],p[new[1]]=p[new[1]],p[old[1]]
            wrong=dict(rev,pos=p)
            fake=new[0]+old[1]
            require(links(wrong,m)['wrong']==[fake] and links(wrong,m)['h']==0,'swap')
            z=empty(rev['closed'])
            for a,w in zip(ARMS,(k,rev,wrong,z,rev,z)):
                rates=[int(a not in 'LB' or v not in (4,8,14,22)) for v,n in ORDERS[g][2]]
                info[s,g,a]=dict(seed=s,g=g,parent=i,arm=a,old=old,newer=new,false_pair=fake,
                                 cut=kcut if a=='K' else rcut,world=w,rates=rates,
                                 target_index=1+ORDERS[g][1].index(SIZE[old[1]]))
    return [dict(slot=i,**info[k]) for i,k in enumerate(schedule_free(),1)]
