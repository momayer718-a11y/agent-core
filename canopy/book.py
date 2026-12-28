"""Publish minimal numeric actions, reconstruct all six counterfactual landscapes."""
import json
from pathlib import Path
from loam import book as basebook,check,traces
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


def detect(e,tgt,actual):
    same=bool(tgt) and set(actual)==set(tgt)
    mask=traces.components(e,tgt) if not same else dict(tested=0,matched=[],active=False)
    return dict(full=same, part=mask['active'], found=int(same or mask['active']),detail=mask)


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
    f=w.source()[0]
    moved=w.shift(f,c['dx'])
    original=detect(e,f,a['picks'])
    shifted=detect(e,moved,a['picks'])
    inspected=[detect(t['expr'],f,t['picks'])['found'] for t in tests]
    trial=any(inspected)
    y=traces.empty_contrast(set(f),set(a['picks']),set(v['fruit']))
    return dict(case=c,info=info,view=v,tests=tests,answer=a,original=original,
                shifted=shifted,prior_trial=trial,blank=y[0],parts=y[1],
                literal=e=='(x+2*y)%5==0',same=original['full'],with_observed_gap=False)


def classify(v):
    return '整图' if v['full'] else '片段' if v['part'] else '无'


def render(r):
    c,v,a,h=(r[t] for t in ('case','view','answer','info'))
    charge='每果 10 分，每空格扣 1 分' if c['cost'] else '每果 1 分，空格不扣分'
    lines=[f"# {c['id']} · {w.LABEL[c['arm']]}",'',
           f"本机封存次序 {h['seq']}。分配型号 `{c['model']}`。{charge}。水平平移量 {c['dx']}。",'',
           '[全部天气](../README.md) · [分组设计](../../PLAN.md) · [最初的采集](../../../loam/live/22/F0.md)','',
           '左图为当下果子 #，右图为本次采集 X。左上角是 (0,0)。','',
           '```text',*basebook.grid(v,a['picks']),'```','','## 有效数值程序','',
           '| 次序 | 选择条件 | 格数 | 果数 | 得分 |','|---|---|---:|---:|---:|']
    for j,t in enumerate(r['tests']+[a]):
        tag=f'试算 {j+1}' if j<len(r['tests']) else ('采集' if h['end'] else '放弃')
        if len(t['picks'])>50:
            tag+='，超量'
        lines.append(f"| {tag} | `{t.get('expr','—')}` | {len(t['picks'])} | {t['n']} | {t['score']} |")
    i,n,j,m=r['parts']
    lines.extend(['',f"看盘 {h['see']} 次，面板拒绝 {h['reject']} 次。空采 {len(a['picks'])-a['n']} 格。",'',
                  f"最终动作中的原图为「{classify(r['original'])}」，平移图为「{classify(r['shifted'])}」。",
                  f"试算出现原图或有效片段 {yes(r['prior_trial'])}。和首代算式逐字相同 {yes(r['literal'])}。",
                  f"只在空格中计算。首代选区内选了 {i}/{n}，选区外选了 {j}/{m}。"])
    for title,z in [('原图',r['original']),('平移图',r['shifted'])]:
        for item in z['detail']['matched']:
            effects=['未定义' if item[k] is None else str(item[k]['flipped']) for k in ('zero','one')]
            lines.append(f"- {title}子式 `{item['piece']}` 改成假或真，分别改变 {effects[0]} 和 {effects[1]} 格。")
    lines+=['','## 公开重放数据','','```json',dump(h),'```','']
    return '\n'.join(lines)


def metric(r,name):
    if name=='orientation':
        return r['original']['found']-r['shifted']['found']
    if name=='whole':
        return int(r['original']['full'])
    return r['original']['found']


def pair(h,x,y,field):
    vals=[]
    for s in range(w.BLOCKS):
        left,right=w.key(s,x),w.key(s,y)
        if left in h and right in h:
            vals.append((s+1,metric(h[left],field),metric(h[right],field)))
    summary=traces.sign([v-u for _,v,u in vals])
    return dict(summary,values=vals,missing=w.BLOCKS-len(vals))


def index(h):
    lines=['# 22 号地的六种后果','',
           f'已重算 **{len(h)} / {w.TOTAL}** 个独立访问。每一行共用天气、型号、计价，点击查原式和逐格结果。','',
           '[最初的行动](../../loam/live/22/F0.md) · [干预方案](../PLAN.md) · [场外参考程序](../DIAGNOSTIC.md)','',
           '整、片指首代实际选过的 20 格整图或有效片段。移整、移片指平移图。无表示均未出现。可同时包含两种图。未完成为破折号。','',
           '| 天气 | 型号 | 空采成本 | 平移 | '+' | '.join(a+' '+w.LABEL[a] for a in w.ARMS)+' |',
           '|---|---|---:|---:|'+'---|'*len(w.ARMS)]
    for s in range(w.BLOCKS):
        model,cost,delta=w.condition(s)
        labels=[]
        for a in w.ARMS:
            k=w.key(s,a)
            if k not in h:
                labels.append('—')
                continue
            row=h[k]
            name=''.join(tag+classify(v)[0] for tag,v in [('',row['original']),('移',row['shifted'])] if v['found'])
            labels.append(f"[{name or '无'}]({s+1:02d}/{a}.md)")
        lines.append(f'| {s+1:02d} | {model} | {cost} | {delta} | '+' | '.join(labels)+' |')
    lines.extend(['','## 已配齐的部分','',
                  '| 比较 | 对数 | 胜 | 负 | 平 |','|---|---:|---:|---:|---:|'])
    for x,y,field,description in [('A','T','orientation','原图相对平移图，A 减 T'),
                                  ('E','H','found','采空减得果'),('K','H','found','等量采空减得果')]:
        z=pair(h,x,y,field)
        lines.append(f"| {description} | {z['n']} | {z['win']} | {z['loss']} | {z['tie']} |")
    lines.extend(['','型号依分配表显示，独立会话与实际操作另行回读。运行 `python3 -B -m canopy.book` 复查。',''])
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
