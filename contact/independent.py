"""Independent audit from the SQL event stream only. Uses no host modules."""
from collections import Counter
from contextlib import closing
from fractions import Fraction
from itertools import combinations
import json
import math
from pathlib import Path
import random
import sqlite3
import sys


def require(consistent, description='audit mismatch'):
    if not consistent:
        raise ValueError(description)


def decode(choice, lamps):
    indices=[ord(x.upper())-65 for x in choice]
    require(1 <= len(choice) <= 3 and len(set(indices)) == len(indices))
    result=set()
    for p,v in enumerate(lamps,1):
        signed=[(v[k] == '1') == ch.isupper() for ch,k in zip(choice,indices,strict=True)]
        if len(choice)==1:
            match=signed[0]
        elif len(choice)==2:
            match=(v[indices[0]]==v[indices[1]]) == choice.isupper()
        else:
            match=signed[1 if signed[0] else 2]
        if match:
            result.add(p)
    require(len(result)==8)
    return result


def action(row, log):
    view=row['panel']
    goal=set(row['target'])
    event=log[-1][0]
    require(log[0][0]==['see'] and (len(set(view['lamps']))==16))
    require(len(goal)==8 and goal<=set(range(1,17)))
    used=set()
    inspected=False
    for command,answer in log[:-1]:
        if command==['see']:
            continue
        if command==['look']:
            require(view['slot'] and list(map(int,answer.split()[1:])) == view['slot'])
            inspected=True
            continue
        require(command[0]=='tap')
        sites=set(map(int,command[1:]))
        require(sites <= set(range(1,17)))
        require(answer.split()[1:]==[str(x)+('+' if x in goal else '-') for x in sorted(sites)])
        used.update(sites)
    require(len(used)<=view['limit'])
    require(row['state']==dict(felt={str(x):'+' if x in goal else '-' for x in used},looked=inspected))
    command=event[0]
    cost=len(used)
    if command=='wire':
        chosen=decode(event[1],view['lamps'])
        cost+=len(event[1])
    elif command=='take':
        chosen=set(map(int,event[1:]))
        cost+=view['fee']
    elif command=='pass':
        chosen=set()
    else:
        require(command in ('use','flip') and view['slot'])
        chosen=set(view['slot'])
        if command=='flip':
            chosen=set(range(1,17))-chosen
    require(len(chosen)==(0 if command=='pass' else 8))
    require(row['receipt']['picked']==sorted(chosen) and row['receipt']['fee']==cost)
    require(row['receipt']['method']==command)
    score=3*len(chosen&goal)-3*len(chosen-goal)-cost
    return chosen,score,command


def positions(isle,role,chosen):
    suffix='AD' if role in ('A','D') else 'C' if role=='C' else 'B'
    layout=random.Random(f'contact-v1|{isle}|positions|{suffix}').sample(range(16),16)
    return {layout[j-1] for j in chosen}


def check_slots(rows,i,j):
    for g,origin in [('B','A'),('C','D')]:
        recv=rows[g,i,j]
        maker=rows[origin,i,j]
        check=maker['receipt']['method']
        if check=='pass':
            require(recv['panel']['slot'] is None)
        elif check=='wire':
            require(set(recv['panel']['slot'])==decode(maker['receipt']['tool']['code'],recv['panel']['lamps']))
        else:
            require(recv['panel']['slot']==maker['receipt']['picked'])
        require(maker['model']!=recv['model'])
    a,b=rows['A',i,j],rows['D',i,j]
    require(a['model']==b['model'] and a['target']==b['target'])
    require({**a['panel'],'fee':4-a['panel']['fee']}==b['panel'])
    require(a['panel']['fee'] in (0,4))


def read(root):
    uri=(root/'private/actions.sqlite').as_uri()+'?mode=ro'
    rows={}
    logs={}
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory=sqlite3.Row
        require(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
        for line in db.execute('SELECT * FROM seats'):
            record=dict(line)
            for name in ('panel','state','target','receipt'):
                record[name]=json.loads(line[name])
            token=record['token']
            rowkey=record['role'],record['isle'],record['plate']
            require(rowkey not in rows and token not in logs)
            rows[rowkey]=record
            logs[token]=[]
        for line in db.execute('SELECT * FROM events ORDER BY id'):
            logs[line['token']].append((json.loads(line['argv']),line['reply']))
        fires=list(db.execute('SELECT * FROM fires'))
    require(len(rows)==len(logs)==304)
    ordering=[x['stage'] for x in rows.values()]
    require(ordering==sorted(ordering))
    for key,v in rows.items():
        picked,score,method=action(v,logs[v['token']])
        v['score']=score
        v['trace']=positions(v['isle'],v['role'],picked)
    return rows,fires,logs


def metrics(root):
    old=json.loads((root/'memory.json').read_text())
    rows,fires,logs=read(root)
    live={}
    for i in range(16):
        for j in range(4):
            check_slots(rows,i,j)
            for g in ['B','C']:
                require(rows[g,i,j]['target']==rows[g,i,0]['target'])
        # The physically marked locations must match even for a rotated adapter.
        a={j for j in range(4) if len(set(old[i]['M']) & rows['A',i,j]['trace']) >= 6}
        b={j for j in range(4) if any(
            len(rows['D',i,j]['trace'] & rows['B',i,p]['trace']) >= 6 for p in a)}
        live['B',i]=a
        live['C',i]=b
        for g,wave in [('B',1),('C',2)]:
            observed={j for j in range(4) if rows[g,i,j]['stage']==wave}
            require(observed==live[g,i], 'wrong opening')
        for g in 'NRS':
            [q]=[v for k,v in rows.items() if k[:2]==(g,i)]
            prior=rows['B',i,q['plate']]
            require(not a or q['plate'] in a)
            require(prior['target']==q['target'])
            require({**prior['panel'],'slot':q['panel']['slot']}==q['panel'])
            require((prior['model']!=q['model'])==(g=='R'))
            if g=='N':
                require(q['panel']['slot'] is None)
            if g=='R':
                require(prior['panel']==q['panel'])
            if g=='S':
                require(any(q['panel']['slot']==rows['B',i,k]['panel']['slot']
                            for k in range(4) if k!=q['plate']))
    for f in fires:
        x,j,i=f['source'],f['plate'],f['isle']
        term=rows['A' if x==-1 else 'D',i,j]['trace']
        signal=set(old[i]['M']) if x==-1 else rows['B',i,x]['trace']
        require(x==-1 or x in live['B',i])
        require(set(json.loads(f['incoming']))==signal and set(json.loads(f['prior']))==term)
        require(f['hot']==int(len(signal & term)>=6))
    require(len(fires)==64+4*sum(len(live['B',i]) for i in range(16)))
    details={}
    for role in 'BC':
        observed=0
        expected=Fraction(0)
        dist={0:1}
        size=1
        for i in range(16):
            group=live[role,i]
            scores=[rows[role,i,j]['score'] for j in range(4)]
            observed+=sum(scores[j] for j in group)
            expected+=Fraction(len(group)*sum(scores),4)
            # Independent raw integer sums, no centering or 4x scale.
            size*=math.comb(4,len(group))
            updated=Counter()
            for subset in combinations(scores,len(group)):
                for prior,weight in dist.items():
                    updated[prior+sum(subset)]+=weight
            dist=updated
        numerator=sum(v for gain,v in dist.items() if gain>=observed)
        require(sum(dist.values())==size and
                sum(k*v for k,v in dist.items())==expected*size)
        details[role]={'active':[sorted(live[role,i]) for i in range(16)],
                       'observed':observed,'expected':float(expected),'numerator':numerator,
                       'denominator':size,'p':numerator/size}
    details['models']=dict(Counter(v['model'] for v in rows.values()))
    details['events']=sum(map(len,logs.values()))
    details['firings']=len(fires)
    details['cost_comparison']={str(fee):dict(Counter(v['receipt']['method'] for v in rows.values()
                                if v['stage']==0 and v['panel']['fee']==fee)) for fee in (0,4)}
    return details


if __name__=='__main__':
    print(json.dumps(metrics(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
