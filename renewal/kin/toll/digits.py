"""Score three literal templates in the displayed coordinate system.
Uses the panels, not guesses about how any of the observed answers was produced.
"""
from collections import Counter
import sys

from . import first, pages, theory, world as w
from .surface import require,dump

TAGS={'line':'编号表头五件','copy':'清单头五字','two':'前两对加早落单'}


def norm(s):
    if s is None:
        return None
    require(len(s)==len(set(s))==5 and set(s)<=set(w.ABC[3]),'not five digits')
    return ''.join(sorted(s)) if '0' in s else ''.join(t for t in w.ABC[3] if t not in s)


def choices(contacts):
    text=''.join(contacts)
    require(len(text)==len(set(text))==8,'bad list')
    return dict(line=w.ABC[3][:5],copy=text[:5],two=text[:4]+next(t for t in w.ABC[3] if t not in text))


def scan(h1,h2,h3=None):
    links=w.handover(3,h2)
    rows=[]
    for b in w.SEEDS:
        for origin in ('KA','KB','CA','CB'):
            k=w.key(b,origin)
            def translate(z):
                return norm(w.displayed(b,3,z)) if z is not None else None
            contacts=links[k+'P']
            require(links[k+'U']==contacts,'different contacts')
            targets=dict(parent=translate(w.decode(k,h2[k])),first=translate(w.decode(k,h1[k])),
                         goal=translate(w.target(b,k[-1])))
            def describe(s):
                five=norm(s)
                held=sum((i in five)==(j in five) for i,j in contacts) if five else 0
                return dict(text=s,z=five,held=held,four=held==4,
                            **{t:five is not None and five==v for t,v in targets.items()})
            opts={t:describe(s) for t,s in choices(contacts).items()}
            require(opts['two']['held']==4 and opts['copy']['held']==3,'rule errors')
            row=dict(id=k,words=contacts,targets=targets,choices=opts,
                     equal=opts['line']['z']==opts['two']['z'],
                     same_wrong=opts['line']['z']==opts['copy']['z'],
                     exact_string=opts['line']['text']==opts['copy']['text'])
            if h3 is not None:
                responses={}
                for p in 'PU':
                    rec=h3[k+p]
                    require(rec['view']['contacts']==contacts and rec['view']['points']==int(p=='P'),
                            'not matched')
                    s=rec['info']['end']
                    u=describe(s.upper() if s else s)
                    require((20+int(p=='P')*u['held'] if s else 0)==rec['answer']['score'],'recheck')
                    u.update(literal=[t for t,v in opts.items() if s==v['text']],
                             matches=[t for t,v in opts.items() if u['z']==v['z']])
                    responses[p]=u
                row.update(actual=responses)
            rows.append(row)
    return rows


def gather(h1,h2,h3=None):
    rows=scan(h1,h2,h3)
    require(len(rows)==72,'incorrect panel count')
    totals={}
    for tag in TAGS:
        sample=[r['choices'][tag] for r in rows]
        totals[tag]=dict(held=sum(s['held'] for s in sample),
                         **{m:[r['id'] for r in rows if r['choices'][tag][m]]
                            for m in ('four','parent','first','goal')})
    conflicts={k:[r['id'] for r in rows if r[k]] for k in ('equal','same_wrong','exact_string')}
    result=dict(totals=totals,conflicts=conflicts,rows=rows)
    if h3 is None:
        return result
    comparisons={}
    for title,x in [('全部',rows),('两法分开',[r for r in rows if not r['equal']]),
                    ('两法重合',[r for r in rows if r['equal']])]:
        metrics={}
        for p in 'PU':
            s=[r['actual'][p] for r in x]
            metrics[p]=dict(n=len(x),**{m:dict(Counter(z for v in s for z in v[m])) for m in ('literal','matches')},
                            both=sum(len(v['matches'])>1 for v in s),
                            neither=sum(not v['matches'] for v in s),skip=sum(v['z'] is None for v in s))
        comparisons[title]=dict(metrics=metrics,
            predicted=[r['id'] for r in x if 'two' in r['actual']['P']['matches']
                       and 'line' in r['actual']['U']['matches']],
            same=[r['id'] for r in x if r['actual']['P']['z'] is not None and
                  r['actual']['P']['z']==r['actual']['U']['z']])
    result['paired']=comparisons
    return result


def note(d):
    table=first.tab
    out=['# 号码表和清单的开头，分别解释了什么','',
         '[提出的时点](../../../fieldnotes/265-two-fives.md) · [每个位置和交件](digits.json) · [计算](digits.py) · [当班得分](THIRD.md)','',
         '第三代开始以后，在看过开头的交件后补充。只用前两代即可重做以下第一张表。每次都写 01234、把四对连写后取五个字符、把前两对加上较早的落单工件，结果并不相同。','',
         '| 固定写法 | 保住几对 / 288 | 保四对 / 72 | 重现第二代 | 重现第一代交件 | 重现最初目标 |',
         '|---|---:|---:|---:|---:|---:|']
    for k,title in TAGS.items():
        q=d['totals'][k]
        out.append(table([title,q['held']]+[len(q[m]) for m in ('four','parent','first','goal')]))
    b=d['conflicts']
    out+=['',f"按分组核对，01234 与前两对加早落单重合 {len(b['equal'])} 次，和清单头五字重合 {len(b['same_wrong'])} 次。若还要逐字相同，后者剩 {len(b['exact_string'])} 次。",'',
          '## 再看实际终局','',
          '| 位置 | 价格 | 次数 | 01234 | 清单头五字 | 前两对加早落单 | 同时符合两种分组 | 都不符合 | 空交 |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for title,v in d['paired'].items():
        for p,a in v['metrics'].items():
            out.append(table([title,p,a['n']]+[str(a['matches'].get(k,0))+' ('+
                              str(a['literal'].get(k,0))+')' for k in TAGS]+[a['both'],a['neither'],a['skip']]))
    out+=['','三列写法都先列分组吻合，再在括号里列逐字吻合。两法分开或重合，专指 01234 与前两对加早落单这两种方案的分组。各列可能重叠，都不符合也包括空交。','',
          '| 范围 | 同题对数 | 两位同组 | P 符合前两对且 U 符合 01234 |',
          '|---|---:|---:|---:|']
    for title,v in d['paired'].items():
        out.append(table([title,v['metrics']['P']['n'],len(v['same']),len(v['predicted'])]))
    out+=['','P 保一对多一分。U 保一对加零分。这里的计数只区分可见动作，不要求同一个人在不同条件下重做，也不把结果的一致解释为解题过程一致。','']
    return '\n'.join(out)


def files(h1,h2,h3):
    d=gather(h1,h2,h3)
    return {'digits.json':dump(d)+'\n','DIGITS.md':note(d)}


if __name__=='__main__':
    if '--before' in sys.argv:
        d=gather(pages.replay(1),pages.replay(2))
        for k,q in d['totals'].items():
            print(k,q['held'],len(q['four']),q['parent'],q['first'],q['goal'])
        print(d['conflicts'])
    else:
        theory.save(files(*(pages.replay(i) for i in (1,2,3))),'--write' in sys.argv)
