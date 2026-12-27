"""Post hoc question in 356. Can a later split actually produce the older red marks?"""
import sys

from .. import world as past, pages as archive, surface as old_terminal
from . import origins as o, world as w, readout as rd, pages, symmetry, successors as sc
from .surface import require, dump


def catalog(b,source):
    meta=w.row(b)
    key=meta['source']
    rec=source[key]
    view=rec['view']
    choice=rec['answer']['picks']
    opt=choice[1:]
    old_score=rec['answer']['score']
    rotor=past.layout(b)
    names=rotor['names'][3]
    red=meta['red']
    actual=o.digits(b,past.decode(key,rec))
    local=not opt or opt==[rotor['mode']]
    require(actual and meta['local']==local and o.digit_edges(b,past.outcome(b,rec))==red,
            'archive drift')
    universe={}
    for cut in o.CUTS:
        z=past.side(names.index(letter) for letter in cut)
        require(o.digits(b,z)==cut,'renaming')
        answer=old_terminal.evaluate(view,' '.join([past.displayed(b,1,z)]+opt))
        marks=o.digit_edges(b,past.outcome(b,dict(case=rec['case'],answer=answer,view=view)))
        preserve=all(o.same(cut,e) for e in red)
        printed=marks==red
        score=answer['score']
        if local:
            require(not printed or preserve,'printed a cross-group edge')
        else:
            require(printed,'changed a bypass route')
        universe[cut]=dict(marks=marks,score=score,preserves=preserve,printed=printed,
                           paid_match=printed and score==old_score,original=cut==actual)
    require(len(universe)==126 and universe[actual]['paid_match'],'true source not recovered')
    return dict(seed=b,source=key,local=local,first=actual,second=meta['old'],red=red,score=old_score,
                rotor=''.join(names[i] for i in rotor['rotors'][1]) if local else None,
                options=opt,cases=universe)


FLAGS=('preserves','printed','paid_match','original')


def tally(rows):
    return dict(n=len(rows),seeds=len({r['seed'] for r in rows}),
                **{q:sum(r[q] for r in rows) for q in FLAGS},
                fits_but_fails=sum(r['preserves'] and not r['printed'] for r in rows),
                printed_but_wrong=sum(r['printed'] and not r['original'] for r in rows),
                paid_but_wrong=sum(r['paid_match'] and not r['original'] for r in rows))


def gather(k):
    require(len(k)==w.SIZE[2],'incomplete')
    source=archive.replay(1)
    catalogs={str(b):catalog(b,source) for b in o.MAIN}
    visits=[]
    for i,v in sorted(sc.normalized(k).items()):
        b=v['seed']
        q=catalogs[str(b)]
        require(rd.original_names(b,2,k[i]['view'])['red']==q['red'],'wrong red panel')
        z=v['zone']
        evidence=q['cases'][z] if z else {x:False for x in FLAGS}
        role='L' if i[3]=='L' else i[3]+i[-1]
        visits.append(dict(id=i,seed=b,zone=z,group=role,local=q['local'],top=v['top'],
                           **{f:evidence[f] for f in FLAGS}))
    counts={}
    for cond in (True,False):
        sub=[v for v in visits if v['local']==cond]
        counts['local' if cond else 'bypass']={tag:tally([r for r in sub if tag=='all' or r['group']==tag])
                                              for tag in ('RV','MV','RN','MN','L','all')}
    return dict(catalogs=catalogs,visits=visits,counts=counts)


def note(data):
    out=['# 能保住每一条红线的答案，当初能留下这些红线吗','',
         '[第 356 条的例子](../../../../fieldnotes/356-a-choice-with-no-past.md) · [计算](red_history.py) · [每题的 126 份旧工单替换及所有结果](red-history.json)','',
         '看到第 11 组以后追加。假设把后人的五五分带回 R 更早的那次工单，保留当时机器、选用的工艺、工价和转盘。逐项复算四条红线和当时的得分。各位后人从未见到这道工单。M 没有那一次交件，也只与相应的 R 比较。以下不涉及第二张蓝线如何产生。','',
         '“保住”要求四对红线均在分区之内。“压出”要求这台机器真的给出完全相同的四对。“同分”还要求旧工单的分数相同。“真交件”只在分区与原始记录相同时成立。两区对调等价。实际当班最高分和这里的旧工单同分是两个不同的问题。','',
         '| 旧工艺 | 后人 | 人数 | 保住 | 压出 | 压出且同分 | 真交件 | 保住却压不出 | 压出同分却非原分组 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,title in [('local','依分组接触'),('bypass','接触独立于分组')]:
        for tag,cell in data['counts'][name].items():
            out.append(rd.tab([title,tag]+[cell[q] for q in ('n',*FLAGS,'fits_but_fails','paid_but_wrong')]))
    out+=['','RV 与 MV 读前人留下的结果，RN 与 MN 读撤线图，L 是装置。按实访数计，同一图多次出现。独立于分组的旧工艺下，任一分组都可压出同样四对，保住它们并非必要。','',
          '## 对每张旧工单枚举全部合法输入','',
          '候选数来自每份旧工单的全部 126 种分区，未加权。另一列列出换班中保住四对却压不出它们的访客。','',
          '| R 最初的记录 | 原分组 | 后一代 R 分组 X | 转盘顺序 | 原分 | 保住 | 压出 | 压出且同分 | 保住却压不出 |',
          '|---|---|---|---|---:|---:|---:|---:|---|']
    for c in data['catalogs'].values():
        miss=[sc.link(v['id']) for v in data['visits'] if v['seed']==c['seed']
              and v['preserves'] and not v['printed']]
        key=c['source']
        out.append(rd.tab([f'[{key}](../first/{key}.md)',c['first'],c['second'],c['rotor'] or '旁路',c['score']]+
                          [sum(v[f] for v in c['cases'].values()) for f in FLAGS[:3]]+['、'.join(miss) or '—']))
    out+=['','这里只给观察者一个更严格的历史检验。能压出原线甚至得分相同，也不能把一次假设性输入算成真的有过。','']
    return '\n'.join(out)


def files(h,k):
    data=gather(k)
    return {'RED-HISTORY.md':note(data),'red-history.json':dump(data)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
