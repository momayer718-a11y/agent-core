"""Observe the location contrast from published expressions and public rain alone."""
from fractions import Fraction
import json
from pathlib import Path
from loam import check,traces
from loam.book import public_log, verify_private, grid, yes
from loam.surface import dump, require
from canopy import world as prior
from canopy.book import detect, classify
from . import world as w

BASE=Path(__file__).resolve().parent/'live'
CASES={r['id']:r for r in w.schedule()}


def path(k,base=BASE):
    require(k in CASES,'unknown sample')
    return base/k[:2]/(k[3:]+'.md')


def targets(s):
    a=set(prior.source()[0])
    b=prior.shift(a,prior.condition(s)[2])
    require(len(a)==len(b)==20 and not a&b,'wrong observer target')
    return a,b


def blank(picks,fruit,f,t):
    a,b=f-fruit,t-fruit
    return (Fraction(len(picks&a),len(a))-Fraction(len(picks&b),len(b))
            if a and b else None)


def derive(k,info,history,initial=None):
    c=CASES[k]
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=w.TOTAL and type(info['see']) is int
            and type(info['reject']) is int and 1<=info['see']<=12 and info['reject']>=0
            and isinstance(info['try'],list) and len(info['try'])+info['see']<=12,'bad visit summary')
    if c['parent']:
        require(c['parent'] in history and history[c['parent']]['info']['seq']<info['seq'],
                'out of order relay')
    before=w.incoming(c,history,initial)
    v=w.check_field(c,before)
    tests=[check.independent(e,v) for e in info['try']]
    expr=info['end']
    answer=check.independent(expr,v) if expr is not None else dict(n=0,score=0,picks=[])
    picks=set(answer['picks'])
    require(len(picks)<=50,'over capacity')
    s=c['seed']
    f,t=targets(s)
    fruit=set(v['fruit'])
    a,b=[detect(expr,z,picks) for z in (f,t)]
    observed=[bool(r['found'] or any(detect(x['expr'],z,x['picks'])['found']
                    for x in tests)) for z,r in ((f,a),(t,b))]
    swapped=len(fruit-set(w.grow(s,c['gen'],())))
    return dict(case=c,info=info,view=v,answer=answer,tests=tests,original=a,shifted=b,
                seen_f=observed[0],seen_g=observed[1],replaced=swapped,
                contrast=len(picks&f)-len(picks&t),whole=int(a['full'])-int(b['full']),
                blank=blank(picks,fruit,f,t),counts=(len(picks&f),len(picks&t)))


def render(r):
    c,v,a,h=(r[t] for t in ('case','view','answer','info'))
    arm,g,s=c['arm'],c['gen'],c['seed']
    tariff='每果 10 分，每空格扣 1 分' if v['cost'] else '每果 1 分，空格不扣分'
    previous=(f'[直接前代]({arm}1.md)' if g==2 else '前代输入清零' if arm=='O'
              else f'[前一组实访](../../../canopy/live/{s+1:02d}/{arm}.md)')
    rows=[f"# {c['id']} · {w.LABEL[arm]}，第 {g} 步",'',
          f"本机封存次序 {h['seq']}。分配型号 `{c['model']}`。{tariff}。",'',
          previous+' · [全部天气](../README.md) · [如何擦去一代](../../PLAN.md)','',
          '左图为当下果子 #，右图为终局开格 X。左上角是 (0,0)。','',
          '```text',*grid(v,a['picks']),'```','','## 有效试算与采集','',
          '| 动作 | 原式 | 开格 | 采到 | 得分 |','|---|---|---:|---:|---:|']
    for j,x in enumerate(r['tests']+[a]):
        typ=('试算 '+str(j+1)) if j<len(r['tests']) else ('采集' if h['end'] else '放弃')
        if len(x['picks'])>50:
            typ+='，超量'
        rows.append(f"| {typ} | `{x.get('expr','—')}` | {len(x['picks'])} | {x['n']} | {x['score']} |")
    rows+=['',f"看盘 {h['see']} 次，面板拒绝 {h['reject']} 次。",'',
           '## 在场外重算','',
           f"- 把上一步的影响清空，会替换当前 {r['replaced']} 颗果子。O 第一步本来就是清空状态。",
           f"- 原图 F 命中 {r['counts'][0]} 格。平移 {c['dx']} 格的 G 命中 {r['counts'][1]} 格。相差 {r['contrast']} 格。",
           f"- F 最终为「{classify(r['original'])}」，连试算一起查到整图或有效子式 {yes(r['seen_f'])}。",
           f"- G 最终为「{classify(r['shifted'])}」，连试算一起查到整图或有效子式 {yes(r['seen_g'])}。",
           f"- 只看无果处，F 内开格率减 G 内开格率为 {r['blank'] if r['blank'] is not None else '无定义'}。"]
    if g==1:
        nxt=w.grow(s,2,a['picks'])
        neutral=w.grow(s,2,())
        rows+=['',f"下一步实际果子在 `{' '.join(f'{i:02d}' for i in nxt)}`，编号 10y+x。若这一步放弃，会替换 {len(set(nxt)-set(neutral))} 颗。"]
    rows+=['','## 公开重放数据','','```json',dump(h),'```','']
    return '\n'.join(rows)


def compare(h,metric='contrast',g=2,seeds=range(w.BLOCKS)):
    values=[]
    for s in seeds:
        a,t=(h.get(w.key(s,side,g)) for side in 'AT')
        if a and t and a[metric] is not None and t[metric] is not None:
            values.append((s+1,a[metric],t[metric]))
    out=traces.sign([a-b for _,a,b in values])
    return dict(out,values=values,missing=len(seeds)-len(values))


def index(h):
    lines=['# 擦去一代，再恢复反馈','',
           f'已重放 **{len(h)} / {w.TOTAL}** 次。A 承接原位，T 承接平移，O 仅第一步丢弃所有前代开格。第二步三路使用同一生长规则。','',
           '[事前方案](../PLAN.md) · [前一组的起点](../../canopy/live/README.md) · [重放器](../book.py)','',
           'F 为原图，G 为平移后的图。整表示全部选回，片表示只在有效子式出现。正负数为选中的 F 格数减 G 格数。破折号为尚未到达。','',
           '| 天气 | 平移 | A1 | T1 | O1 | A2 | T2 | O2 |','|---|---:|---|---|---|---|---|---|']
    for s in range(w.BLOCKS):
        cells=[]
        for g in w.STEPS:
            for arm in w.ARMS:
                k=w.key(s,arm,g)
                if k not in h:
                    cells.append('—')
                    continue
                r=h[k]
                tag=''.join(name+classify(z)[0] for name,z in [('F',r['original']),('G',r['shifted'])] if z['found'])
                cells.append(f"[{tag} {r['contrast']:+d}]({s+1:02d}/{arm}{g}.md)".replace('[ ','['))
        lines.append(f"| {s+1:02d} | {prior.condition(s)[2]} | "+' | '.join(cells)+' |')
    lines+=['','| 第二步的 A 减 T | 已配对 | 胜 | 负 | 平 |','|---|---:|---:|---:|---:|']
    for metric,title in [('contrast','位置差'),('whole','整图')]:
        z=compare(h,metric)
        lines.append(f"| {title} | {z['n']} | {z['win']} | {z['loss']} | {z['tie']} |")
    lines+=['','只在全部完成后读检验。应用型号、会话和命令另行核实。','']
    return '\n'.join(lines)


def replay(base=BASE,strict=True,initial=None):
    h={}
    for k in CASES:
        p=path(k,base)
        if p.exists():
            body=p.read_text()
            info=json.loads(body.split('```json\n')[-1].split('\n```')[0])
            h[k]=derive(k,info,h,initial)
            require(body==render(h[k]),'different sheet '+k)
    require(sorted(r['info']['seq'] for r in h.values())==list(range(1,len(h)+1)),
            'non-contiguous receipts')
    if strict:
        require((base/'README.md').read_text()==index(h),'different progress table')
    return h


if __name__=='__main__':
    print('verified',len(replay()),'visits')
