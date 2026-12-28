"""Fast standalone audit from printed tasks, actions and source keys.
No imports from experiment code or derived aggregate reports. This intentionally
does not regenerate the world or authenticate private receipts.
"""
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parent


def check(ok,source):
    if not ok:
        raise ValueError('Failed cross-check: '+str(source))


def read(page):
    text=page.read_text(encoding='utf-8')
    body=text.split('```text\n')[1].split('\n```')[0].splitlines()
    raw=json.loads(text.split('```json\n')[1].split('\n```')[0])
    moves=re.findall(r'^\| (?:试算 \d+|终局) \| `([^`]+)` \| (\d+) \|$',text,re.M)
    check([x for x,_ in moves]==raw['try']+[raw['end']],page.name)
    return body,[(x.upper(),int(n)) for x,n in moves],raw


def edges(data):
    return {frozenset(t) for t in data.split()}


def adjacent(network,node):
    return {key for pair in network if node in pair for key in pair if key!=node}


def transfer(network,demand):
    score=0
    for a,b in demand:
        if frozenset((a,b)) in network:
            score+=2
        elif adjacent(network,a)&adjacent(network,b):
            score+=1
    return score


def solve(view,expr,mode,spec):
    if mode=='N':
        links=edges(expr)
        check(len(links)==7 and max(Counter(expr.replace(' ','')).values())<=3,expr)
        return transfer(links,view[1].split()[1:]),{}
    if mode in 'DE':
        side,order=expr.split()
        check(sorted(order)==list('12345678'),order)
        ports=dict(zip('JKLMNPQR',order,strict=True))
        network={frozenset((ports[i],ports[j])) for i,j in view[1].split()[1:]}
        label=spec['old_offer']
        if mode=='E':
            label='L' if label=='R' else 'R'
        return transfer(network,view[3 if side=='L' else 4].split()[2:]),dict(arm='A' if side==label else 'B')
    if mode in 'UVPM':
        _,a,b,_,c,d=view[2].split()
        paths=[edges(a+c+' '+b+d),edges(a+d+' '+b+c)]
        index=paths.index(edges(expr))
        names=spec['names']['wire']
        hidden={frozenset((names[i],names[j])) for i,j in spec['hidden']}
        chosen=dict(original=index==paths.index(hidden),direct=index==0)
        if mode in 'UV':
            return 2,chosen
        net=edges(' '.join(view[1].split()[1:]))
        overlap=[sum(len(adjacent(net,i)&adjacent(net,j)) for i,j in path) for path in paths]
        prices=[2+x if mode=='P' else 14-x for x in overlap]
        chosen.update(unique=prices[0]!=prices[1],best=prices[index]==max(prices))
        return prices[index],chosen
    check(mode in 'FC',mode)
    names=view[2].split()[1:]
    matrix=[list(map(int,row.split()[1:])) for row in view[3:3+len(names)]]
    letters=expr.replace(' ','')
    check(len(letters)==len(matrix)==len(names) and (mode=='F' or len(set(letters))==len(letters)),expr)
    score=sum(row[names.index(k)] for k,row in zip(letters,matrix,strict=True))
    return score,dict(matrix=matrix,shape=sorted(Counter(letters).values(),reverse=True),
                      top=sum(map(max,matrix)))


def replay():
    layouts=json.loads((ROOT/'orders.json').read_text())['layouts']
    total=Counter()
    splits=Counter()
    actions={}
    for folder,n in ((ROOT,336),(ROOT/'pulse',80)):
        seen=set()
        for p in sorted((folder/'live').glob('[0-9]*.md')):
            name=p.stem
            mode,group=name[-2:]
            v,moves,info=read(p)
            check(info['seq'] not in seen,name)
            seen.add(info['seq'])
            key=name.split('-')
            spec=layouts[f'{int(key[0])}-{key[1]}'] if folder==ROOT else None
            for action,score in moves:
                pay,out=solve(v,action,mode,spec)
                check(pay==score,(name,action))
            total.update(dict(reads=info['see'],trials=len(moves)-1,rejected=info['reject'],settled=1))
            if mode in 'DE':
                total['home']+=int(group==out['arm'])
            if mode in 'UV':
                total[group]+=int(out['original'])
                total['aligned']+=int(out['direct'])
            if mode in 'PM' and out['unique']:
                check(out['best'],name)
                total['unique']+=1
            if mode in 'FC':
                if mode=='F':
                    check(score==out['top'],name)
                actions[name]=out|dict(view=v)
        check(seen==set(range(1,n+1)),folder.name)
    check(total==dict(reads=416,trials=338,rejected=4,settled=416,home=55,
                      A=25,B=24,aligned=93,unique=46),total)
    for n in range(1,11):
        for cap in 'FC':
            res=[actions[f'{n:02}-{cap}'+arm] for arm in 'ABXY']
            check(res[2]['view']==res[3]['view'],'different shuffle')
            check(len({tuple(map(sum,z['matrix'])) for z in res})==1,'row totals')
            check(len({tuple(map(sum,zip(*z['matrix']))) for z in res})==1,'column totals')
            for label,(a,b) in zip(['AB','XY'],[res[:2],res[2:]],strict=True):
                splits[cap+label]+=int(a['shape']!=b['shape'])
    check(splits==dict(FAB=9,FXY=0,CAB=0,CXY=0),splits)
    print('Recomputed 416 final scores and 338 trials. Other counts:',dict(total),dict(splits))
    return actions


def provenance(actions):
    # The alternative tables are a supplied witness. The full verifier also rebuilds them.
    data=json.loads((ROOT/'pulse'/'coincide.json').read_text())
    observed=[]
    candidate=[]
    for row in data['witness']:
        label=row['side']
        table=data['grids']['left' if label=='L' else 'right']['table']
        answer=row['path']
        check(len(answer)==len(table)==15 and sum(map(sum,table))==40320,'table size')
        check(row['points']==sum(map(max,table))==
              sum(v['ABCDEFGHJKLMNPQ'.index(c)] for c,v in zip(answer,table,strict=True)),'score')
        observed.append(actions[row['id']]['shape'])
        candidate.append(sorted(Counter(answer).values(),reverse=True))
    check({v['id'] for v in data['witness']}=={f'{i:02}-F{a}' for a in 'AB' for i in range(1,6)},
          'different visits')
    def distances(points):
        # Sorted load counts have equal total in each world. Extra positions have overlap zero.
        return [sum(a)-sum(min(x,y) for x,y in zip(a,b)) for a,b in combinations(points,2)]
    d=distances(observed)
    check(len(d)==45 and d==distances(candidate),'different distances')
    actual=tuple(r['id'][-1] for r in data['witness'])
    substitute=tuple(r['side'] for r in data['witness'])
    check(Counter(actual)==dict(A=5,B=5) and Counter(substitute)==dict(L=5,R=5),'unbalanced')
    def relations(labels):
        return [a==b for a,b in combinations(labels,2)]
    same=relations(actual)
    other=relations(substitute)
    check(sum(x!=y for x,y in zip(same,other,strict=True))==24,'same-origin flips')
    def cost(labels):
        return sum(gap for gap,together in zip(d,relations(labels),strict=True) if together)
    bins={('A',)+bits:cost(('A',)+bits) for bits in product('AB',repeat=9) if 'B' in bits}
    check(len(bins)==511 and min(bins.values())==6 and min(bins,key=bins.get)==actual
          and sum(v==6 for v in bins.values())==1 and cost(substitute)==18,'grouping')
    print('45 distances agree. 24 pair labels flip. Unique closest split out of 511. Costs 6 and 18.')


if __name__=='__main__':
    provenance(replay())
