"""Standalone reader of the printed records. Python standard library, no study imports.

Uses 10-bit masks and 45-bit equivalence relations. Reads actual table rows, prices and
contact lists. Never reads a visit receipt, SQL file, private station or model response.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
STAGES={1:'first',2:'second',3:'third'}
ALL=1023
EDGES=list(combinations(range(10),2))
HALVES=[n for n in range(1,1024,2) if n.bit_count()==5]


def expect(condition,reason):
    if not condition:
        raise ValueError(reason)


def bit(i):
    return 1<<i


def canonical(chosen):
    n=sum(map(bit,chosen))
    expect(n.bit_count()==5 and n<=ALL,'not a half')
    return n if n&1 else n^ALL


def same(n,i,j):
    return bool(n&bit(i))==bool(n&bit(j))


def flags(n):
    return sum(bit(k) for k,(i,j) in enumerate(EDGES) if same(n,i,j))


MASK={n:flags(n) for n in HALVES}


def decode(q):
    return canonical(q) if q is not None else None


def links(pairs):
    expect(len(pairs)==4 and len({x for q in pairs for x in q})==8,'not four disjoint pairs')
    return sum(bit(EDGES.index(tuple(sorted(q)))) for q in pairs)


def emit(z,rotor):
    positions={v:i for i,v in enumerate(rotor)}
    pairs=[]
    for side in [z,z^ALL]:
        tray=sorted([k for k in range(10) if bit(k)&side],key=positions.get)
        pairs.extend([tray[:2],tray[2:4]])
    return links(pairs)


def candidates(m):
    fits=[z for z,mask in MASK.items() if m&mask==m]
    expect(len(fits)==6,'wrong number of four-pair cuts')
    return fits


def expressions(raw):
    line=re.compile(r'^\| (?:试算 \d+|终局) \| (?:`([A-Za-z0-9 ]+)`|放弃) \| (\d+) \|$',re.M)
    ops=[(offer or None,int(n)) for offer,n in line.findall(raw)]
    info=json.loads(raw.split('```json\n')[1].split('\n```')[0])
    expect([q for q,_ in ops]==info['try']+[info['end']],'different recorded submissions')
    return ops,info


def prices(block,panel,names):
    book=panel['letters']
    rows=[t.split() for t in block.splitlines() if re.fullmatch(r'[A-Z]( [0-9]){10}',t)]
    expect([row[0] for row in rows]==list(book),'unknown item')
    table=[list(map(int,row[1:])) for row in rows]
    expect(table==panel['matrix'],'printed matrix differs')
    a,b=panel['mark']
    i,j=names.index(a),names.index(b)
    bonus=panel['premium']
    expect(a+b+' 两件若同槽，另加 '+str(bonus)+' 分。' in block,'printed premium')
    sort={}
    pos=[book.index(t) for t in names]
    for z in HALVES:
        loss=sum(table[pos[u]][pos[v]] for u,v in EDGES if same(z,u,v))
        sort[z]=100-loss+bonus*same(z,i,j)
    fees={l:(bool(u),int(f)) for l,u,f in [(k,*v) for k,v in panel['options'].items()]}
    if fees:
        for label,(local,fee) in fees.items():
            phrase='每槽内' if local else '从全部'
            expect(re.search(label+r'  '+phrase+'[^\n]+费用 '+str(fee)+' 分。',block),'printed fee')
    return sort,fees


def parse(k,g,l,raw,orders):
    ops,info=expressions(raw)
    block=raw.split('```text\n')[1].split('\n```')[0]
    names=l['names'][g]
    goal=canonical(l['source' if k[4]=='A' else 'moved']) if k[4] in 'AB' else None
    mark=None
    if g==1:
        panel=orders['panels'][k]
        values,charges=prices(block,panel,names)
        ref=panel['reference']
        if ref:
            z=canonical(names.index(i) for i in ref)
            expect('可直接用的分槽 '+ref in block and '加分后得 '+str(values[z])+' 分' in block,'reference')
        else:
            expect('可直接用' not in block,'unexpected clue')
    else:
        pairs=next(t for t in block.splitlines() if t.startswith('接触清单')).split()[1:]
        mark=links([[names.index(i) for i in pair] for pair in pairs])
        hit=re.search(r'清单中每对在同一([架室])加 (\d) 分',block)
        expect(hit and hit[1]==('架' if g==2 else '室'),'wrong task')
        unit=int(hit[2])
        expect(unit==int(g==2 or k.endswith('P')),'unit price')
        values={z:20+unit*(mark&mask).bit_count() for z,mask in MASK.items()}
        charges={}
    seen=[]
    for expr,score in ops:
        if expr is None:
            expect(score==0,'not a pass')
            z,local,fee=None,False,0
        else:
            word,*mode=expr.upper().split()
            expect(len(word)==5 and len(set(word))==5 and len(mode)==int(bool(charges)),'bad action')
            z=canonical(names.index(i) for i in word)
            local,fee=charges[mode[0]] if mode else (True,0)
            expect(values[z]-fee==score,'table score')
        seen.append((z,score))
    projected=None
    if g<3:
        projected=emit(z,l['rotors'][g]) if local else links(l['base' if g==1 else 'exit3'])
    return dict(z=z,goal=goal,fee=fee,local=local,out=projected,mark=mark,
                optimum=max(values.values()),top=score==max(values.values()),value=score,
                seq=info['seq'],trials=len(ops)-1,refused=info['reject'],
                better=any(v>score for _,v in seen),cheaper=any(v>score and q==z for q,v in seen))


def load(stage=3,folder=HERE,partial=False):
    book=json.loads((folder/'orders.json').read_text())
    data={}
    for g in range(1,stage+1):
        h={}
        for k in book['order'][str(g)]:
            path=folder/STAGES[g]/(k+'.md')
            if partial and g==stage and not path.exists():
                continue
            l=book['layout'][str(int(k[:2]))]
            p=parse(k,g,l,path.read_text(),book)
            if g==2 and k[3]=='Z':
                r=k[4]
                if r in 'XY':
                    expected=links(l['base'])
                else:
                    cut=canonical(l[dict(A='source',B='moved',H='ref')[r]])
                    expected=emit(cut,l['rotors'][1])
                expect(expected==p['mark'],'wrong comparison')
            elif g>1:
                expect(data[g-1][k[:5]]['out']==p['mark'],'wrong predecessor')
            h[k]=p
        expect(sorted(q['seq'] for q in h.values())==list(range(1,len(h)+1)),'order')
        data[g]=h
    return data


def paid(k,q):
    return ((k[3] in 'KO' and q['goal']==q['z'] and q['value']==94 and q['optimum']==96)
            or (k[3]=='C' and q['local'] and q['fee']==1))


def chain(k,data):
    x,y=data[1][k],data[2][k]
    other=data[2][k[:3]+('ZX' if k[3]=='C' else 'ZH')]
    k0=x['goal']
    return bool(paid(k,x) and x['z']==k0 and k0 in candidates(y['mark'])
                and k0 not in candidates(other['mark']) and y['z']==k0 and other['z'] not in (None,k0))


def digest(data):
    counts={}
    for g,h in data.items():
        counts[g]=dict(n=len(h),best=sum(q['top'] for q in h.values()),passed=sum(q['z'] is None for q in h.values()),
                       trials=sum(q['trials'] for q in h.values()),rejected=sum(q['refused'] for q in h.values()))
    for t in 'OKEPCFR':
        group={k:r for k,r in data[1].items() if k[3]==t}
        counts[1][t]=dict(n=len(group),match=sum(q['goal']==q['z'] for q in group.values()),
                          paid=sum(paid(k,q) for k,q in group.items()),
                          local=sum(q['local'] for q in group.values()))
    if 2 in data:
        for t in 'KCO':
            counts[2][t]=sum(chain(k,data) for k in data[2] if k[3]==t and
                              k[:3]+('ZX' if t=='C' else 'ZH') in data[2])
        results=Counter()
        for k,v in data[2].items():
            if k[3] not in 'KC':
                continue
            x=data[1][k]
            shared=set(candidates(v['mark']))&set(candidates(v['out']))
            results['unique']+=len(shared)==1
            results['later']+=int(x['local'] and x['z']!=v['z'] and shared=={v['z']})
            results['unrelated']+=int(not x['local'] and len(shared)==1)
        counts[2]['joint']=dict(results)
    if 3 in data:
        for p in 'PU':
            group={k:q for k,q in data[3].items() if k[5]==p}
            def matches(k,q,g):
                return q['z'] is not None and q['z']==data[g][k[:5]]['z']
            counts[3][p]=dict(goal=sum(q['z']==q['goal'] for q in group.values()),
                              first=sum(matches(k,q,1) for k,q in group.items()),
                              second=sum(matches(k,q,2) for k,q in group.items()),
                              held=sum(q['z'] in candidates(q['mark']) for q in group.values()))
    return counts


def verify(data,folder=HERE):
    for g,h in data.items():
        obj=json.loads((folder/(STAGES[g]+'.json')).read_text())
        idx={q['id']:q for q in obj['rows']}
        expect(set(idx)==set(h),'report coverage')
        for k,r in h.items():
            v=idx[k]
            expect(decode(v['z'])==r['z'] and r['top']==v['highest' if g==1 else 'top']
                   and r['value']==v['score'],'wrong outcome')
            if g==1:
                expect(v['fee']==r['fee'] and v['local']==r['local'] and links(v['edges'])==r['out']
                       and v['checked_mode']==r['cheaper'] and v['checked']==r['better']
                       and v['same']==(r['goal']==r['z']) and paid(k,r)==(v['paid_press'] or v['paid_group']),
                       'first report')
            else:
                expect(r['mark']==links(v['edges']),'wrong printed links')
                if k[3]!='Z':
                    for name,goal in [('target',r['goal']),('previous',data[g-1][k[:5]]['z'])]:
                        item=v['tests'][name]
                        if goal is None:
                            expect(item is None,'imaginary origin')
                        else:
                            similarity=None if r['z'] is None else 45-(MASK[r['z']]^MASK[goal]).bit_count()
                            expect(item['agreement']==similarity and item['exact']==(goal==r['z'])
                                   and item['fits']==(goal in candidates(r['mark'])),'misclassified')
        if g==2:
            expect(len(obj['contrasts'])==252,'missing comparison')
            for trial in obj['contrasts']:
                expect(trial['chain']==chain(trial['id'],data),'wrong chain')
            records=json.loads((folder/'authors.json').read_text())['rows']
            for trial in records:
                r=h[trial['id']]
                common=set(candidates(r['mark']))&set(candidates(r['out']))
                expect(common=={canonical(z) for z in trial['common']},'different joint solution')
        if g==3:
            terminal=json.loads((folder/'projection.json').read_text())
            for row in terminal:
                k=row['id']
                r=data[2][k[:5]]
                z=h[k]['z']
                common=set(candidates(r['mark']))&set(candidates(r['out']))
                expect(row['exact']==(common=={z}) and row['chose_common']==(z in common),'wrong projection')


if __name__=='__main__':
    stage=next((int(a) for a in sys.argv[1:] if a.isdigit()),3)
    data=load(stage,partial='--partial' in sys.argv)
    if '--check' in sys.argv:
        verify(data)
    print(json.dumps(digest(data),ensure_ascii=False))
