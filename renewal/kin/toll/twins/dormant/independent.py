"""Read only public files. No scoring, transfer, mapping or replay implementation is imported."""
from itertools import combinations
from pathlib import Path
from collections import Counter
import json
import re
import sys

HERE=Path(__file__).resolve().parent
ALPH='ABCDEFGHIJK'.replace('I','')
WARM=[a+b+c for a in 'FP' for b in 'XY' for c in 'WENZ']+['LX','LY']
COLD=[a+b for a in 'FP' for b in 'XY']
CUTS=[set('0'+''.join(p)) for p in combinations('123456789',4)]


def require(ok,info):
    if not ok:
        raise ValueError(info)


def normalize(letters,numbering):
    if not letters or letters=='NN':
        return None
    digits={str(numbering.index(c)) for c in letters}
    if len(digits)==5 and '0' not in digits:
        digits=set('0123456789')-digits
    return ''.join(sorted(digits))


def same(positions,e):
    return len(set(positions)&set(e))!=1


def meaning(graph):
    base=graph['red']+graph['blue']
    allowed=[''.join(sorted(z)) for z in CUTS if all(same(z,x) for x in base)]
    require(sorted(graph['zones'].values())==sorted(allowed) and len(allowed)==2,'wrong base')
    free=sorted(set('0123456789')-set(''.join(graph['blue'])))
    labels={}
    for two in combinations(free,2):
        e=''.join(two)
        labels[e]=''.join(c for c in 'XY' if same(graph['zones'][c],e)) or '-'
    require(labels==graph['code'] and Counter(labels.values())=={'X':2,'Y':2,'XY':1,'-':1},'codebook')
    for k in 'XY':
        require(labels[graph['start'][k]['edge']]==k,'inconsistent starting wire')


def parse(raw,model,graph,numbering,incoming,pay,fee):
    require(sorted(numbering)==list(ALPH) and f'型号 `{model}`' in raw,'model or mapping')
    lines=raw.split('```text\n')[1].split('\n```')[0].splitlines()
    require(len(lines)==11 and ALPH in lines[0],'panel length')
    for i,rail in enumerate(('red','blue'),1):
        decoded=sorted(normalize(edge,numbering) for edge in lines[i].split()[1:])
        require(decoded==sorted(graph[rail]),'changed scaffold')
    wire=lines[3].split()[1]
    prev=normalize(wire,numbering) if wire!='无' else None
    require(prev==incoming,'physical transfer')
    ports=set(ALPH)-set(''.join(lines[2].split()[1:]))
    require(len(ports)==4 and lines[4].split()[1].split('。')[0]==''.join(sorted(ports)),'wrong ports')
    require(f'同区加 {pay} 分' in lines[5] and f'接线扣 {fee} 分' in lines[7],'wrong rule')
    info=json.loads(raw.split('```json\n')[1].split('\n```')[0])
    shown=[int(z) for z in re.findall(r'^\| (?:终局|试算 \d+) \| [^|]* \| (\d+) \|$',raw,re.M)]
    ops=info['try']+[info['end']]
    require(len(ops)==len(shown),'wrong score rows')
    final=None
    for action,score in zip(ops,shown,strict=True):
        if action is None:
            require(score==0,'pass score')
            final=(None,None,0)
            continue
        zone,out=action.upper().split()
        require(len(zone)==len(set(zone))==5 and set(zone)<=set(ALPH),'bad split')
        require(out=='NN' or len(out)==len(set(out))==2 and set(out)<=ports,'bad output')
        z,e=normalize(zone,numbering),normalize(out,numbering)
        fixed=graph['red']+graph['blue']
        total=sum(same(z,k) for k in fixed+[prev,e] if k)
        require(score==20+total*pay-int(bool(e))*fee,'wrong score')
        final=(z,e,score)
    return final,info['seq'],len(ops)-1,'\n'.join(lines)


def read(through=13,where=HERE):
    plan=json.loads((where/'orders.json').read_text())
    roots=json.loads((where/'origins.json').read_text())
    require(len(roots)==14,'seeds')
    for graph in roots.values():
        meaning(graph)
    current={}
    rows={}
    trials=same_inputs=0
    for g in range(1,through+1):
        order=dict(plan['orders'][str(g)])
        folder=where/('early','middle','late','wake')[(g-1)//4]
        seen={}
        seqs=set()
        for seed,graph in roots.items():
            names=plan['panels'][str(g)][seed]
            for t in WARM if g==13 else COLD:
                k=f'{g:02}-{int(seed):02}-{t}'
                start=graph['start'][t[1]]['edge']
                if g==1 or t.startswith('L'):
                    entry=start
                elif t[-1] in 'EZ':
                    entry=None
                else:
                    entry=current[seed,t[:2]]
                pay=int(g==13 and (t[0]=='L' or t[-1] in 'WE'))
                fee=int(g<13 and t[0]=='P')
                model=order.pop(k)
                raw=(folder/(k+'.md')).read_text()
                require(raw.startswith('# '+k+' '),'misplaced record')
                (z,e,s),seq,n,view=parse(raw,model,graph,names,entry,pay,fee)
                token=seed,entry,pay,fee
                if token in seen:
                    require(seen[token]==(view,model),'additional variation between identical cases')
                    same_inputs+=1
                seen[token]=(view,model)
                seqs.add(seq)
                trials+=n
                if g<13:
                    current[seed,t]=e
                rows[k]=dict(zone=z,out=e,score=s,incoming=entry,model=model)
        low=56*((g-1)%4)
        require(not order and seqs==set(range(low+1,low+(252 if g==13 else 56)+1)),'wave order')
    return rows,dict(through=through,visits=len(rows),trials=trials,repeated_panels=same_inputs)


if __name__=='__main__':
    print(read(int(sys.argv[1]) if len(sys.argv)>1 else 13)[1])
