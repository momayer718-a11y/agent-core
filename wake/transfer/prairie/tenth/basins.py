"""Classify both transient time and the complete periodic tail under a fixed next inlet."""
from collections import Counter
from typing import NamedTuple
from hashlib import sha256
from chamber import A, DEADLINE, N, WALL, move, csv_text
from ports import DOORS, MAIN, responses


class Tail(NamedTuple):
    cycle: int       # smallest member
    phase: int       # eventual position at challenge index 0, measured from cycle
    depth: int       # iterations before entering cycle
    size: int
    total: int
    on: int
    peak: int        # maximum over all future challenges, including transient


def decompose(line):
    end = [None]*N
    for start in range(N):
        if end[start] is not None:
            continue
        path,when = [],{}
        i = start
        while end[i] is None and i not in when:
            when[i] = len(path)
            path.append(i)
            cost,i,_ = line[i]
            assert cost>0 and len(path)<=N
        if end[i] is None:
            ring = path[when[i]:]
            key = min(ring)
            values = [line[j][0] for j in ring]
            size = len(ring)
            total = sum(values)
            on = sum(t<=DEADLINE for t in values)
            peak = max(values)
            for j in ring:
                end[j] = Tail(key,(when[j]-when[key])%size,0,size,total,on,peak)
            del path[when[i]:]
        for j in reversed(path):
            cost,k,_ = line[j]
            h = end[k]
            end[j] = Tail(h.cycle,(h.phase-1)%h.size,h.depth+1,h.size,h.total,h.on,max(h.peak,cost))
    return end


def travel(b,entry,doors):
    side = entry
    for t in range(1,64*N+1):
        cell = side//4
        out = side^(1 if (b>>cell)&1==0 else 3)
        b ^= 1<<cell
        yield t,cell,side%4,out%4,b
        if out in doors:
            return
        side = move(out)
    raise AssertionError('capped')


def distance(i,j):
    return abs(i//4-j//4)+abs(i%4-j%4)


def sign(u,v):
    return (u>v)-(u<v)


SUMMARY = ('B','next','same_board','same_cycle_shift','distinct','mean_better','mean_same',
           'mean_worse','on_better','on_same','on_worse','gain','loss','sustained_gain',
           'sustained_loss','remote_gain','remote_loss','cycles','largest_cycle','max_depth',
           'longest_to_repeat')
DETAIL = ('board','hot','cold_cycle','cold_phase','cold_depth','cold_peak',
          'hot_cycle','hot_phase','hot_depth','hot_peak','mean','on','gain_tier','loss_tier')
RING = ('B','next','cycle','size','total','on','max','basin')
SELECT = ('B','kind','tier','board')


def compare(b,table,x,tails):
    first,line = table[A],table[x]
    n = Counter()
    candidates = {1:(0,-1),-1:(0,-1)}
    detail = [DETAIL]
    for i,cold in enumerate(tails):
        first_cost,j,_ = first[i]
        hot = tails[j]
        if cold.cycle==hot.cycle:
            n['same_board' if cold.phase==hot.phase else 'same_cycle_shift'] += 1
        else:
            n['distinct'] += 1
        better = sign(cold.total*hot.size,hot.total*cold.size)
        on = sign(hot.on*cold.size,cold.on*hot.size)
        n[['mean_same','mean_better','mean_worse'][better]] += 1
        n[['on_same','on_better','on_worse'][on]] += 1
        if x==A:
            assert cold.cycle==hot.cycle and better==on==0
        pos = neg = 0
        if first_cost<=DEADLINE:
            low,high = line[i][0],line[j][0]
            pos = int(low>DEADLINE>=high)
            neg = int(high>DEADLINE>=low)
            n['gain'] += pos
            n['loss'] += neg
            if on>0:
                pos = 2
            if on<0:
                neg = 2
            gain = low>DEADLINE and cold.on<cold.size and hot.peak<=DEADLINE
            loss = high>DEADLINE and hot.on<hot.size and cold.peak<=DEADLINE
            if gain or loss:
                route = list(travel(i,A,(A,b)))
                assert len(route)==first_cost and route[-1][-1]==j
                remote = all(distance(cell,x//4)>1 for _,cell,*_ in route)
                if gain:
                    pos = 3+int(remote)
                    n['sustained_gain'] += 1
                    n['remote_gain'] += remote
                if loss:
                    neg = 3+int(remote)
                    n['sustained_loss'] += 1
                    n['remote_loss'] += remote
        for s,tier in ((1,pos),(-1,neg)):
            if tier>candidates[s][0]:
                candidates[s] = (tier,i)
        detail.append((i,j,cold.cycle,cold.phase,cold.depth,cold.peak,
                       hot.cycle,hot.phase,hot.depth,hot.peak,better,on,pos,neg))
    sizes = Counter(h.cycle for h in tails)
    cycles = [(b,x,k,tails[k].size,tails[k].total,tails[k].on,tails[k].peak,sizes[k])
              for k in sorted(sizes)]
    row = (b,x,*(n[key] for key in SUMMARY[2:17]),len(sizes),max(h.size for h in tails),
           max(h.depth for h in tails),max(h.depth+h.size for h in tails))
    picked = [(b,('gain' if s==1 else 'loss'),*candidates[s]) for s in (1,-1)]
    return row,cycles,picked,detail


def census(get=responses):
    rows,rings,picked,hashes = [SUMMARY],[RING],[SELECT],[('B','next','sha256')]
    for b in DOORS:
        table = get(b)
        for x in (A,b):
            row,cycles,chosen,detail = compare(b,table,x,decompose(table[x]))
            rows.append(row)
            rings.extend(cycles)
            if x==b:
                picked.extend(chosen)
            text = csv_text(detail)
            hashes.append((b,x,sha256(text.encode()).hexdigest()))
            if x==b==MAIN:
                main = text
    return csv_text(rows),csv_text(rings),csv_text(picked),csv_text(hashes),main


if __name__=='__main__':
    from pathlib import Path
    for name,text in zip(('long','cycles','selected','tail_hash','tails'),census(),strict=True):
        print(name,len(text))
        if len(text)<3900000:
            Path(name+'.csv').write_text(text)
