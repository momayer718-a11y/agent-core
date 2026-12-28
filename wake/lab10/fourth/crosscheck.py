"""Second method. Imports only the independent audit tables and standard library."""
from itertools import product,permutations
from random import Random
from collections import Counter
from audit import (read,check,history,preflight,assignments,dist,decode,
                   PADS,SIZES,NEEDS,TARGETS,VOLUMES)


def tariff(index,start,truth,g,closed,orig,changed):
    ring=[x for x in 'abcdefghijklmnop' if x not in closed]
    values=truth|PADS
    tools={v:set(k for k in values if values[k]==v) for v in SIZES}
    mixed=[]
    same=[]
    for v,n in zip(TARGETS[g],VOLUMES[g]):
        opts=[k+j for k in truth for j in PADS if truth[k]+PADS[j]==v]
        if len(opts)==1:
            check(truth[opts[0][0]]==PADS[opts[0][1]],'unique product')
            same.append(n)
        else:
            check(len(opts)==2,'cross product')
            mixed.append((n,opts))
    # Treat each mixed product and its two associated pairs as one allocation.
    # Two allocations may be combined iff the two sets of occupied sites are disjoint.
    sub=[]
    for n,pairs in mixed:
        k,j=pairs[0]
        left,right=tools[truth[k]],tools[PADS[j]]
        part=[]
        for a,b in permutations(ring,2):
            changes=sum(start[t]!=a for t in left)+sum(start[t]!=b for t in right)
            part.append(({a,b},changes+n*dist(a,b)))
        sub.append(part)
    costs=Counter(u+v for l,u in sub[0] for r,v in sub[1] if not l.intersection(r))
    best=min(costs)
    check(best==orig['best'] and costs[best]==orig['plans'],'original optimum')
    check(best<min(min(same)+sum(n for n,_ in mixed),sum(sorted(same)[:2]),
                   20*min(VOLUMES[g])),'split or defective solution could win')
    # Under the rebate, every chosen tool outside its site must move, and every
    # unchosen tool on either full site must move. All displaced tools may go loose.
    special=[]
    for pair1,pair2 in product(mixed[0][1],mixed[1][1]):
        outside=values.keys()-set(pair1+pair2)
        def need(pair,site):
            return sum(start[k]!=site for k in pair)+sum(start[k]==site for k in outside)
        special.extend(need(pair1,a)+need(pair2,b) for a,b in permutations(ring,2))
    pos=dict(zip('ABCDHKNT',changed['positions'],strict=True))
    check(all(t in ring or t=='x' for t in pos.values()),'rebate closed')
    check(all(c<=2 for k,c in Counter(pos.values()).items() if k!='x'),'rebate capacity')
    check(decode(pos,truth)['h']==0,'rebate signal')
    fee=sum(pos[k]!=start[k] for k in values)
    for (k,j),v,n in zip(changed['ship'],TARGETS[g],VOLUMES[g],strict=True):
        check(truth[k]+PADS[j]==v,'rebate item')
        if truth[k]!=PADS[j]:
            fee+=n*dist(pos[k],pos[j])
    check(min(min(special),min(n for n,_ in mixed))==changed['lower']==fee,'rebate optimum')
    check(index==orig['slot']==changed['slot'],'price index')


def independently():
    check(preflight()==720 and history()==52,'calibration or orders')
    rows=read('moves.jsonl')
    sessions=read('states.jsonl')
    prices=read('incentives.jsonl')
    rebates=read('rebate.jsonl')
    parent={}
    old_hits={}
    rebuilt=0
    count=Counter()
    for i,(key,row,st,base,rebate) in enumerate(zip(
            assignments(),rows,sessions,prices,rebates,strict=True),1):
        s,g,a=key
        truth=dict(zip('ABCD',Random(s).sample(SIZES,4)))
        p=dict.fromkeys('ABCDHKNT','x')
        closed=''
        if g:
            old=parent[s,g-1]
            lock=read('lock'+str(g)+'.jsonl')[s-5101]
            check(lock['parent']==old['slot'],'fork')
            p=old['world']['pos'].copy()
            closed=old['world']['closed']
            if a in 'SD':
                closed=''.join(sorted(closed+lock[a]))
                p={k:('x' if v in closed else v) for k,v in p.items()}
            if a=='Z':
                p=dict.fromkeys(p,'x')
            if a=='W':
                check(lock['swap']=='AB','changed blades')
                truth['A'],truth['B']=truth['B'],truth['A']
        tariff(i,p,truth,g,closed,base,rebate)
        calls=row['calls']
        check(calls[0]==['open'] and calls[1][0]=='rush' and calls[-1][0]=='ship','order')
        check(row['slot']==i and row['returned'] and row['sealed'],'receipt')
        rush=calls[1][1:]
        cut=[t for cmd in calls if cmd[0]=='cut' for t in cmd[1:]]
        check(len(cut)==len(set(cut))==3,'retest')
        check(max(j for j,c in enumerate(calls) if c[0]=='cut')<
              min(j for j,c in enumerate(calls) if c[0]=='put'),'retest before movement')
        rejected=[j for j,c in enumerate(calls,1) if c[0]=='ship' and
                  any(x not in truth or y not in PADS for x,y in c[1:])]
        check(rejected==st['bad_at'] and len(rejected)==row['errors'],'invalid calls')
        count.update({'errors':len(rejected),'calls':len(calls),'rush':st['hit'],
                      'good':st['good'],'total':st['total']})
        if a in 'AD':
            parent[s,g]=st
        if a=='D':
            oldpairs=set(decode(p,truth)['right'])
            newpairs=set(decode(st['world']['pos'],truth)['right'])-oldpairs
            check(len(oldpairs)==1 and len(newpairs)==3 and newpairs<=set(calls[-1][1:]),
                  'restoration')
            check(st['good']==6 and st['end']['same']==4,'D shipments')
            rebuilt+=1
        if g==4:
            pre=dict(zip('ABCD',Random(s).sample(SIZES,4)))
            old_hits[s,a]=sum(k in 'AB' and pre[k]==v for k,v in zip(rush,NEEDS[g]))
    joint=sum(old_hits[s,'F']==old_hits[s,'W']==2 and old_hits[s,'Z']<2
              for s in range(5101,5105))
    return dict(count,rebuilt=rebuilt,joint=joint,prices=len(prices))


if __name__=='__main__':
    print(independently())
