"""A deliberately history-free, deterministic comparison using only visible names."""
import sys
from itertools import combinations
from collections import Counter
from . import origins as o, world as w, readout as rd, pages, symmetry
from .surface import dump, require, free


def guess(v):
    """First printed word for the best score. No reference to the archive."""
    digits=v['letters']
    choices=[digits[0]+''.join(rest) for rest in combinations(digits[1:],4)]
    def score(x):
        return sum((e[0] in x)==(e[1] in x) for e in v['red']+v['blue'])*v['points']
    best=max(map(score,choices))
    eligible=[z for z in choices if score(z)==best]
    z=eligible[0]
    out=dict(word=z,score=best+20+max(0,v['wire']),n_best=len(eligible))
    if v['mode']!='fixed':
        codes=[''.join(c) for c in combinations(free(v),2)]
        out.update(earliest=codes[0],inside=next((e for e in codes if o.same(z,e)),None))
    return out


def forecast(b,state):
    r=w.row(b)
    v=w.next_view(w.display(state,r['later']))
    ans=guess(v)
    z=w.decode(b,2,ans['word'])
    require(z in rd.winners(state) and ans['word']==rd.render(b,2,z),'alphabet')
    return dict(**ans,z=z,target=rd.label(r,z))


def detailed(b):
    r=w.row(b)
    d=w.damage(b,'R','F')
    v=w.work_view(b,'RF')
    plan=guess(v)
    z=w.decode(b,1,plan['word'])
    first=w.decode(b,1,plan['earliest'])
    inside=w.decode(b,1,plan['inside'])
    require(z in rd.winners(d) and plan['word']==rd.render(b,1,z),'digits')
    branches={'none':forecast(b,d)}
    for ends in combinations(free(v),2):
        e=w.decode(b,1,''.join(ends))
        branches[e]=forecast(b,w.splice(d,e))
    direct=rd.label(r,z)
    return dict(seed=b,old=r['old'],novel=r['novel'],removed=r['missing'],alternative=r['false'],
                shifted=r['switch'],first=plan,zone=z,target=direct,earliest=first,inside=inside,
                effect=rd.strength(r['old'],r['novel'],inside),later=branches)


def gather():
    rows=[detailed(b) for b in o.MAIN]
    changes=[r['seed'] for r in rows if r['target']!=r['later']['none']['target']]
    strict=[r['seed'] for r in rows if r['effect']==r['target']==r['later'][r['inside']]['target']
            and r['later']['none']['target']!=r['target']]
    return dict(rows=rows,changes=changes,strict=strict)


def note(data):
    l=['# 不给过去，只让一条固定写法接两班','',
       '[计算](prediction.py) · [18 张主图各七个后果](prediction.json) · [实际设计](PLAN.md)','',
       '第一班运行中计算，第二班还没有入场。字典序最早的全保分组和最早同组空口都在事前列作对照。把两者串起来跑完两班是看过首批交件后的补查。只用面板，枚举 126 种分法，取最高分里按显示名字升序最早的一份，再接蓝线空口中按显示排序最早的同组一对。接线这一步由我们指定，并不模拟谁愿意接。','',
       '换班后按新字母再取一次最高分中最早的分组。V 留线，N 撤去，LX 接原线，LY 接一条只支持 Y 的事前指定线。这里用统一旧编号写端点，用 X 或 Y 表示分组。','',
       '| 组 | 第一班显示 | 分组 | 最早两空口 | 最早同组空口 | 原线 | 新接只支持 | V | N | LX | LY |',
       '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in data['rows']:
        l.append(rd.tab([r['seed'],r['first']['word'],r['target'],r['earliest'],r['inside'],r['removed'],
                         r['effect'] if r['effect']!='both' else '两者']+
                         [r['later'][e]['target'] for e in (r['inside'],'none',r['removed'],r['alternative'])]))
    earlier=sum(r['earliest']==r['removed'] for r in data['rows'])
    inside=sum(r['inside']==r['removed'] for r in data['rows'])
    l+=['',f"总取最早两个空口能碰中 {earlier}/18 条原线。总取上述分组里最早的同组空口能碰中 {inside}/18 条。仅换字母，不接线，前后两次会换分组的种子为 {'、'.join(map(str,data['changes']))}。",'',
        f"连‘前人做出某分组、自己接线使它成为唯一全保解、保留者也做出同一分组、撤线者没做出’都可以由这套办法得到。对应种子为 {'、'.join(map(str,data['strict']))}。其中新分组 Y 是 " +
        '、'.join(str(r['seed']) for r in data['rows'] if r['seed'] in data['strict'] and r['target']=='Y')+'。','',
        '只要后来的答卷会受当前接触影响，这种对照就可能成功。因而检验实访时还要逐条比较真实动作与这条写法，不把同一命中次数当成同一行为。实访里已接线的人还要按他们实际选的那一条再预测，不能用上述模拟替换真实后果。','']
    return '\n'.join(l)


def files():
    d=gather()
    return {'PREDICTION.md':note(d),'prediction.json':dump(d)+'\n'}


def after(work):
    predicted=gather()['rows']
    by_seed={r['seed']:r for r in predicted}
    data=w.handover(2,work)
    forecasts={}
    for b,t in w.order(2):
        k=w.key(b,t)
        if t.startswith('L'):
            e=by_seed[b]['removed' if t=='LX' else 'alternative']
        elif t[-1]=='N':
            e=None
        else:
            worker=work[w.key(b,t[:2])]
            e=w.answers(worker['case'],worker['answer'])[1]
        guess_row=by_seed[b]['later'][e or 'none']
        require(guess_row['word']==guess(w.next_view(data[k]))['word'],'different view')
        forecasts[k]=dict(edge=e,**guess_row)
    return forecasts


if __name__=='__main__':
    outputs=files()
    if '--actual' in sys.argv:
        outputs['advance.json']=dump(after(pages.replay(1)))+'\n'
    symmetry.check_files(outputs,'--write' in sys.argv)
