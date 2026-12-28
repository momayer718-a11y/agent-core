"""Publish minimal numeric actions, reconstruct the missing line and its counterfactual landscape."""
import json
from pathlib import Path
from loam import book as basebook,check
from loam.surface import dump,require
from . import world as w

BASE=Path(__file__).resolve().parent/'live'
CASES={c['id']:c for c in w.schedule()}
public_log=basebook.public_log
verify_private=basebook.verify_private
yes=basebook.yes


def path(k,base=BASE):
    require(k in CASES,'unknown sample')
    return base/k[:2]/(k[-1]+'.md')


def derive(k,info,history=None):
    c=CASES[k]
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=w.TOTAL and type(info['see']) is int and
            type(info['reject']) is int and 1<=info['see']<=12 and info['reject']>=0
            and isinstance(info['try'],list) and len(info['try'])+info['see']<=12,'not numeric study data')
    v=w.check_field(c)
    tests=[check.independent(e,v) for e in info['try']]
    e=info['end']
    a=check.independent(e,v) if e is not None else dict(n=0,score=0,picks=[])
    require(len(a['picks'])<=50,'capacity')
    group=c['seed']//8
    f,_,_,line=w.inputs(group)
    _,visible,absent=w.pair(c['seed'])
    fixed=line-(visible-absent)
    picked=set(a['picks'])
    require(len(fixed)==9 and not fixed&set(v['fruit']),'wrong common empty cells')
    return dict(case=c,info=info,view=v,tests=tests,answer=a,nine=len(fixed & picked),
                line=len(line & picked),full=int(picked==f),other=int(picked==f-line),
                tried=any(set(t['picks'])==f for t in tests),same=picked==f)


def render(r):
    c,v,a,h=(r[t] for t in ('case','view','answer','info'))
    charge='每果 10 分，每空格扣 1 分' if c['cost'] else '每果 1 分，空格不扣分'
    s=c['seed']
    group=s//8
    old,g,axis,no,_=w.CASES[group]
    j,x,y=w.pair(s)
    lines=[f"# {c['id']} · {w.LABEL[c['arm']]}",'',
           f"本机封存次序 {h['seq']}。分配型号 `{c['model']}`。{charge}。对应 {axis}={no}。",'',
           f'[全部天气](../README.md) · [分组设计](../../PLAN.md) · [直接来源](../../../loam/live/{old+1:02}/P{g}.md)','',
           '左图为当下果子 #，右图为本次采集 X。左上角是 (0,0)。','',
           '```text',*basebook.grid(v,a['picks']),'```','','## 有效数值程序','',
           '| 次序 | 选择条件 | 格数 | 果数 | 得分 |','|---|---|---:|---:|---:|']
    for j,t in enumerate(r['tests']+[a]):
        tag=f'试算 {j+1}' if j<len(r['tests']) else ('采集' if h['end'] else '放弃')
        if len(t['picks'])>50:
            tag+='，超量'
        lines.append(f"| {tag} | `{t.get('expr','—')}` | {len(t['picks'])} | {t['n']} | {t['score']} |")
    lines += ['',f"看盘 {h['see']} 次，面板拒绝 {h['reject']} 次。空采 {len(a['picks'])-a['n']} 格。",'',
              '## 观察者的比较','',
              f"两路同一天气。V 的 {min(x-y):02} 在 N 移到 {min(y-x):02}，另外 17 颗不动。",
              f"这条线两边都没有果的九格开了 {r['nine']} 格。整条线共开 {r['line']} 格。",
              f"最终恰选首代全图 {yes(r['full'])}，恰选去掉一条线的其余四条 {yes(r['other'])}。试算出现全图 {yes(r['tried'])}。",
              '', '## 公开重放数据', '', '```json',dump(h),'```','']
    return '\n'.join(lines)


def index(h):
    lines=['# 只移一颗 · 逐次记录','', f'已封存 {len(h)} / {w.TOTAL}。每个人只见到一张盘。', '',
           '[事前方案](../PLAN.md) · [来源和天气](../world.py) · [复查](../book.py)', '',
           'V 有提示，N 没有提示。链接内的数字是两边都空的九格中选了几格。全表示整图回到首代，四表示只选其余四条。', '',
           '| 天气 | 移动 | 分配型号 | V | N |', '|---|---|---|---|---|']
    for s in range(w.BLOCKS):
        _,a,b=w.pair(s)
        texts=[]
        for arm in w.ARMS:
            k=w.key(s,arm)
            r=h.get(k)
            if not r:
                texts.append('—')
                continue
            tag='全' if r['full'] else '四' if r['other'] else ''
            texts.append(f"[{r['nine']}{tag}]({s+1:02}/{arm}.md)")
        lines.append(f"| {s+1:02} | {min(a-b):02} → {min(b-a):02} | {CASES[k]['model']} | {texts[0]} | {texts[1]} |")
    lines+=['','型号按分配表显示，身份和回显另行回读。运行 `python3 -B -m residue.book` 复查。','']
    return '\n'.join(lines)


def replay(base=BASE,strict=True):
    h={}
    for k in CASES:
        p=path(k,base)
        if p.exists():
            contents=p.read_text()
            info=json.loads(contents.split('```json\n')[-1].split('\n```')[0])
            r=derive(k,info)
            require(contents==render(r),'public sheet differs '+k)
            h[k]=r
    require(sorted(r['info']['seq'] for r in h.values())==list(range(1,len(h)+1)),'sequence gap')
    if strict:
        require((base/'README.md').read_text()==index(h),'different index')
    return h


if __name__=='__main__':
    print('verified',len(replay()),'visits')
