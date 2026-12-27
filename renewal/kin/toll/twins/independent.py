"""Second route from public panels to outcomes, using only Python standard library.

Does not import the simulator, scoring, history loader or any of the analysis code.
Read the recorded choices and rewards before looking at derived tables.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
NAMES='0123456789'
LETTERS='ABCDEFGHJK'
SPLITS=['0'+''.join(t) for t in combinations('123456789',4)]


def need(test,where):
    if not test:
        raise ValueError('failed independent replay in '+str(where))


def source(p):
    return json.loads((HERE/p).read_text())


def normalize(word):
    if len(word)==5 and '0' not in word:
        word=set(NAMES)-set(word)
    return ''.join(sorted(word))


def old(names,printed):
    return normalize(''.join(str(names.index(ch)) for ch in printed))


def value(s,z):
    return sum(len(set(z).intersection(e))!=1 for color in s for e in s[color])


def best(s):
    points={v:value(s,v) for v in SPLITS}
    n=max(points.values())
    return n,[z for z in SPLITS if points[z]==n]


def ranked(s,names,rate):
    all_names=sorted(names)
    choices=[]
    for a in SPLITS:
        x={names[int(ch)] for ch in a}
        x=x if all_names[0] in x else set(all_names)-x
        choices.append((-value(s,a)*rate,''.join(sorted(x)),a))
    negative,word,z=min(choices)
    return z,word,-negative


def action(s,names,line,kind,wire,rate):
    if line is None:
        return None,None,0
    parts=line.upper().split()
    need(len(parts) in {'code':[2],'optional':[1,2],'fixed':[1]}[kind],line)
    word=parts[0]
    need(len(word)==len(set(word))==5 and set(word)<=set(names),word)
    zone=old(names,word)
    connect=None
    if len(parts)==2 and (parts[1]!='NN' or kind!='code'):
        pair=parts[1]
        need(len(pair)==len(set(pair))==2 and set(pair)<=set(names),pair)
        connect=old(names,pair)
        need(set(connect).isdisjoint(''.join(s['blue'])),line)
    return zone,connect,20+rate*value(s,zone)+(wire if connect else 0)


def build(groups,key,g,first):
    n,t=key.split('-')
    r=groups[str(int(n))]
    names=r['names' if g==1 else 'later']
    need(sorted(names)==list(NAMES if g==1 else LETTERS),key)
    layer={a:list(r[a]) for a in ['red','blue']}
    need(layer==r['matched'],key)
    x,y=r['old'],r.get('novel')
    need(x==r['original'][-1] and x!=y and y not in r['original'],key)
    removed=None
    if g==1:
        kind='optional' if t[1]=='O' else 'code'
        wire={'C':-1,'B':1}.get(t[1],0)
        rate=int(t[1]!='Z')
        if t[1]!='I':
            removed=r['easy' if t[1]=='D' else 'missing']
            layer['blue'].remove(removed)
        if t[1]=='S':
            layer['red']=list(r['switch'])
    else:
        kind='fixed'
        rate=1
        wire=0
        layer['blue'].remove(r['missing'])
        if t in ('LX','LY'):
            e=r['missing' if t=='LX' else 'false']
        elif t[-1]=='N':
            e=None
        else:
            e=first[key[:-1]]['edge']
        if e:
            layer['blue']=sorted(layer['blue']+[e])
    return layer,names,removed,x,y,kind,wire,rate


def decode(text,groups,key,g,model,first):
    s,names,removed,x,y,kind,wire,rate=build(groups,key,g,first)
    panel,=re.findall(r'```text\n([^\x60]*)\n```',text)
    lines=panel.splitlines()
    need(lines[0].startswith('十座设备 '+''.join(sorted(names))+'，'),key)
    for i,color in [(1,'red'),(2,'blue')]:
        vals=lines[i].split()[1:]
        if vals==['无']:
            vals=[]
        need(sorted(old(names,e) for e in vals)==s[color] and vals==sorted(vals),key)
    need(('每条加 '+str(rate)+' 分') in lines[3],key)
    if g==1:
        cost={0:'加 0 分',1:'加 1 分',-1:'扣 1 分'}[wire]
        free=sorted({names[int(a)] for a in NAMES if a not in ''.join(s['blue'])})
        need('编号为 '+''.join(free)+'。' in lines[5] and '接线本身'+cost in lines[6],key)
        need(('不接写 NN' in lines[7])==(kind=='code'),key)
    else:
        need('接线' not in panel and 'NN' not in panel,key)
    blocks=[json.loads(b) for b in re.findall(r'```json\n(.*)\n```',text)]
    need(len(blocks)==3-g and text.startswith('# '+key+' · '),key)
    data=blocks[0]
    ts=data['seq']
    need('封存序号 '+str(ts)+'。分配型号 `'+model+'`' in text,key)
    need(f"查看 {data['see']} 次，拒绝 {data['reject']} 次。" in text and 1<=data['see']<=12
         and data['see']+len(data['try'])<=12 and data['reject']>=0,key)
    table=[row[2:-2].split(' | ') for row in text.splitlines() if row.startswith(('| 试算 ','| 终局 '))]
    answers=data['try']+[data['end']]
    need(len(answers)==len(table),key)
    tested=[]
    for i,(expr,(label,word,score)) in enumerate(zip(answers,table,strict=True),1):
        need(label==('终局' if i==len(table) else '试算 '+str(i)),key)
        need(word==('放弃' if expr is None else '`'+expr+'`'),key)
        z,e,reward=action(s,names,expr,kind,wire,rate)
        need(int(score)==reward,key)
        if i<len(table):
            tested.append(z)
    post={k:list(v) for k,v in s.items()}
    if e:
        post['blue']=sorted(post['blue']+[e])
    if g==1:
        need(blocks[1]==post,key)
    b=int(key[:2])
    n,leaders=best(post)
    allowed=leaders if n==sum(map(len,post.values())) else []
    first_z,first_word,limit=ranked(s,names,rate)
    result='X' if z==x else 'Y' if y and z==y else 'J' if z and z==groups[str(b)].get('different') else 'other' if z else '-'
    effect=None
    if g==1 and b<=18 and key[-1] in 'FBOCZ':
        effect='none' if not e else 'X' if allowed==[x] else 'Y' if allowed==[y] else 'both' if len(allowed)==2 else 'neither'
    return dict(id=key,edge=e,zone=z,seq=ts,score=reward,top=reward==20+limit+max(0,wire),result=result,
                restored=bool(removed and e==removed),effect=effect,allowed=allowed,leaders=leaders,
                post=post,guess=first_z,printed=first_word,tried=tested,panel=panel,pass_count=int(z is None),
                actions=data['see']+len(tested)+data['reject']+1,rejected=data['reject'])


def readshift(g,groups,orders,first,partial=False):
    folder=HERE/('work' if g==1 else 'next')
    names={q.stem for q in folder.glob('*.md') if q.name!='README.md'}
    agenda=dict(orders['orders'][str(g)])
    need(names<=set(agenda) and (partial or names==set(agenda)),folder.name)
    records={k:decode((folder/(k+'.md')).read_text(),groups,k,g,agenda[k],first) for k in sorted(names)}
    need(sorted(r['seq'] for r in records.values())==list(range(1,1+len(names))),folder.name)
    if g==1:
        for k,r in records.items():
            other=k[:3]+('M' if k[3]=='R' else 'R')+k[4]
            if other in records:
                need(r['panel']==records[other]['panel'] and agenda[k]==agenda[other],k)
    return records


def report(records):
    rows=list(records.values())
    return dict(n=len(rows),trials=sum(len(x['tried']) for x in rows),actions=sum(x['actions'] for x in rows),
                rejected=sum(x['rejected'] for x in rows),passes=sum(x['pass_count'] for x in rows),
                top=sum(x['top'] for x in rows))


def assert_records(records,table,fields):
    need(set(records)=={v['id'] for v in table} and len(records)==len(table),'row count')
    for v in table:
        for k in fields:
            need(records[v['id']][k]==v[k],v['id']+' '+k)


def branches(key,groups,records):
    n,t=key.split('-')
    r=groups[str(int(n))]
    s,names,removed,x,y,kind,wire,rate=build(groups,key,2,records)
    if t=='LX':
        edge=r['missing']
    elif t=='LY':
        edge=r['false']
    elif t[-1]=='V':
        edge=records[key[:-1]]['edge']
    else:
        edge=None
    z,word,points=ranked(s,names,1)
    optimal,leaders=best(s)
    need(points==optimal and z in leaders,key)
    return dict(edge=edge,z=z,word=word,score=20+points,n_best=len(leaders),
                target='X' if z==x else 'Y' if z==y else 'other')


def first_shift(groups,orders,records,check):
    q=report(records)
    q['paired']=sum('R'==k[3] for k in records)
    q['all_swaps']=sum(5 for k,v in records.items() if v['edge'] and k[4]!='I')
    q['arms']={}
    for t in 'IDFCBOZS':
        s=[v for k,v in records.items() if int(k[:2])<=18 and k[-1]==t]
        q['arms'][t]=dict(n=len(s),top=sum(v['top'] for v in s),restored=sum(v['restored'] for v in s),
                          connected=sum(bool(v['edge']) for v in s),effects=dict(Counter(v['effect'] for v in s if v['effect'])),
                          result=dict(Counter(v['result'] for v in s)))
    q['advance']={k:branches(k,groups,records) for k,_ in orders['orders']['2']}
    early=[r for k,r in records.items() if int(k[:2])<=18 and k[-1]=='F' and r['seq']<=114 and r['edge']]
    later=[r for k,r in records.items() if int(k[:2])<=18 and k[-1]=='F' and r['seq']>114 and r['edge']]
    q['F_at_cut']=[sum(r['effect']=='both' for r in sub) for sub in (early,later)]
    need(q['paired']==168 and q['n']==336 and len(q['advance'])==252,'counts')
    if check:
        derived=source('work.json')
        assert_records(records,derived['rows'],('seq','edge','result','zone','score','effect','restored','top','post'))
        for row in derived['rows']:
            v=records[row['id']]
            need(v['allowed']==row['compatible'] and v['tried']==[t['zone'] for t in row['attempts']],row['id'])
        for arm,stats in q['arms'].items():
            group=derived['groups'][arm+'-RM']
            need(all(group[k]==v for k,v in stats.items()),arm)
        need(q['advance']==source('advance.json'),'advance')
        wires=source('wires.json')
        need(wires['groups']['whole']['swaps']==q['all_swaps'],'wire count')
        n=0
        for item in wires['rows']:
            k=item['id']
            record=records[k]
            for op in item['all']:
                post=record['post']
                blue=sorted([e for e in post['blue'] if e!=record['edge']]+[op['edge']])
                score,leaders=best(dict(blue=blue,red=post['red']))
                need(leaders==op['leaders'] and op['allowed']==(leaders if score==len(blue)+len(post['red']) else []),k)
                n+=int(not op['actual'])
        need(q['all_swaps']==n,'missing alternatives')
        tally=source('redundancy.json')['groups']
        need(q['F_at_cut']==[tally['Fbefore']['closed'],tally['Fafter']['closed']],'cutoff')
    return q


def second_shift(groups,records,second,advance,check):
    q=report(second)
    q['pairs']=[]
    for seed in range(1,19):
        b=str(seed).zfill(2)
        w=groups[str(seed)]
        names=[b+'-'+a+t for a in 'RM' for t in 'FBO']
        controls=[second[k+'N'] for k in names]
        need(len({c['panel'] for c in controls})==1,b)
        for k in names:
            a=records[k]
            u,v=second[k+'N'],second[k+'V']
            need((v['panel']==u['panel'])==(a['edge'] is None),k)
            full=a['allowed']
            target=full[0] if len(full)==1 and a['edge'] else None
            both=u['top'] and v['top']
            change=bool(target and v['zone']==target and u['zone']!=target)
            strict=change and target==a['zone']
            never=bool(target and target not in a['tried']+[a['zone']] and
                       (k[3]=='M' or target not in w['original']))
            six=all(r['top'] and r['zone']!=target for r in controls)
            reverse=change and a['zone']==u['zone'] and u['zone'] in [w['old'],w['novel']]
            flag=('X' if target==w['old'] else 'Y') if strict else None
            q['pairs'].append(dict(id=k,strict=flag,strict_both=strict and both,strict_six=strict and both and six,
                                   both_top=both,edge=a['edge'],effect=a['effect'],matched=change,
                                   reverse=reverse,reverse_both=reverse and both,before_unseen=never,
                                   created_contrast=never and change,created_six=never and change and both and six,
                                   same=u['zone'] is not None and u['zone']==v['zone'],current=a['result'],
                                   n=u['result'],v=v['result'],n_hit=u['zone']==advance[k+'N']['z'],
                                   v_hit=v['zone']==advance[k+'V']['z']))
    q['predicted']=sum(r['zone']==advance[k]['z'] for k,r in second.items())
    q['calibration']={which:sum(v['result']==which for k,v in second.items() if k.endswith('L'+which))
                      for which in 'XY'}
    q['strict']={t:[p['id'] for p in q['pairs'] if p['strict']==t] for t in 'XY'}
    if check:
        refs=source('successors.json')
        assert_records(second,refs['rows'],('seq','zone','result','score','top'))
        assert_records({v['id']:v for v in q['pairs']},refs['pairs'],tuple(q['pairs'][0]))
        for t in 'XY':
            need(refs['groups']['FBO-RM'][t]['strict']==len(q['strict'][t])
                 and refs['predictions']['L'+t]['best']==q['calibration'][t],t)
        need(refs['predictions']['all']['exact']==q['predicted'],'forecast')
    return q


def run(through=2,check=False):
    groups,orders=source('origins.json'),source('orders.json')
    first=readshift(1,groups,orders,{})
    result=first_shift(groups,orders,first,check)
    predictions=result.pop('advance')
    full={'work':result}
    if through==2:
        second=readshift(2,groups,orders,first)
        full['next']=second_shift(groups,first,second,predictions,check)
    if check:
        for num,key in enumerate(full,1):
            a=source(f'receipts{num}.json')['activity']
            need(all(full[key][f]==a[f] for f in ('actions','trials','passes')) and
                 full[key]['n']==a['visits'] and full[key]['actions']==a['matched'],key)
    return full


if __name__=='__main__':
    result=run(1 if '--first' in sys.argv else 2,'--check' in sys.argv)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':')))
