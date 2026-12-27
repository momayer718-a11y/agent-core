"""Blind repairs. Distinguish the endpoints' order, the reward direction and the old edge set."""
from collections import Counter
from functools import lru_cache
import sys

from . import graphs as g, world as w, pages, verify, readout as rr, shadow
from .surface import require,dump,evaluate


@lru_cache(None)
def case(b,r,a):
    return shadow.observation(b,r,a)


def visit(t):
    c=t['case']
    b,r,k,a = (c[q] for q in ('block','seed','task','arm'))
    v=t['view']
    q=case(b,r,a)
    choice=t['answer']['picks']
    old=q['old'].split()
    other=q['other'].split()
    direct=sorted(''.join(sorted(z)) for z in zip(v['left'],v['right']))
    require(choice in (old,other,[]) and direct in (old,other),'invalid repair')
    direction='X' if choice==old else 'Y' if choice else '-'
    printed='X' if direct==old else 'Y'
    require((q['printed']==printed)==(k!='V'),'different printed order')
    x,y=(evaluate(v,e)['score'] for e in (q['old'],q['other']))
    require(x-y==q['delta']*dict(U=0,V=0,P=1,M=-1)[k],'different gap')
    require(t['answer']['score']==dict(X=x,Y=y).get(direction,0),'not the selected payment')
    return dict(id=c['id'],seq=t['info']['seq'],b=b,r=r,a=a,k=k,model=c['model'],
                choice=direction,printed=printed,old=q['old'],foil=q['other'],x=x,y=y,
                score=t['answer']['score'],delta=q['delta'],sym=bool(q['swaps']),
                optimal=bool(choice) and t['answer']['score']==max(x,y),
                direct=bool(choice) and direction==printed,expr=t['info']['end'],
                tried=len(t['tests']))


def group(rows):
    return dict(n=len(rows),old=sum(z['choice']=='X' for z in rows),
                foil=sum(z['choice']=='Y' for z in rows),passed=sum(z['choice']=='-' for z in rows),
                straight=sum(z['direct'] for z in rows),optimal=sum(z['optimal'] for z in rows),
                strict=sum(z['x']!=z['y'] for z in rows),
                best=sum(z['optimal'] and z['x']!=z['y'] for z in rows),
                tried=sum(z['tried']>0 for z in rows))


def pair(d,x,y):
    counter=Counter()
    for b,r in w.PAIRS:
        m,n=(d.get(w.key(b,r,t,a)) for t,a in (x,y))
        if m and n:
            counter[m['choice']+n['choice']]+=1
    return {key:counter[key] for key in ('XX','XY','YX','YY')}|{'pass':sum(v for k,v in counter.items() if '-' in k)}


def contrast(rows):
    d={q['id']:q for q in rows}
    agreements={}
    for a in w.ARMS:
        uv,pm=Counter(),Counter()
        for b,r in w.PAIRS:
            u,v,p,m=(d.get(w.key(b,r,t,a)) for t in 'UVPM')
            if u and v:
                label=u['choice']+v['choice']
                if 'X' in label and 'Y' in label:
                    require(u['direct']==v['direct'],'switch without print reversal')
                    label='straight' if u['direct'] else 'cross'
                uv[label]+=1
            if p and m:
                pm['strict' if p['delta'] else 'tied',p['choice']+m['choice']]+=1
        agreements[a]={'flat':dict(uv),'policies':{'-'.join(k):n for k,n in pm.items()}}
    return dict(public=agreements,contrast={k:pair(d,k+'A',k+'B') for k in 'UVPM'})


def analyze(h):
    rows=sorted((visit(t) for t in h.values() if t['case']['task'] in 'UVPM'),key=lambda q:q['seq'])
    stats={}
    for a in ('AB','A','B'):
        base=[q for q in rows if q['a'] in a]
        for m in ('UV','P','M','PM','U','V'):
            v=[q for q in base if q['k'] in m]
            s=group(v)
            s.update(sym=group([q for q in v if q['sym']]),resolved=group([q for q in v if not q['sym']]),
                     plus=group([q for q in v if q['delta']>0]),
                     zero=group([q for q in v if q['delta']==0]),
                     minus=group([q for q in v if q['delta']<0]))
            stats[a+'-'+m]=s
    by_block={str(b):[group([q for q in rows if q['b']==b and q['k'] in 'UV' and q['a']==a])
                      for a in 'AB'] for b in g.BLOCKS}
    by_model={m:[group([q for q in rows if q['model']==m and q['k'] in 'UV' and q['a']==a])
                 for a in 'AB'] for m in w.MODELS}
    return dict(rows=rows,stats=stats,by_block=by_block,by_model=by_model,**contrast(rows))


def frac(q):
    return f"{q['old']}/{q['n']}"


def note(data):
    s=data['stats']
    ua,ub=s['A-UV'],s['B-UV']
    p,m=s['AB-PM'],s['AB-UV']
    d={q['id']:q for q in data['rows']}
    title={'U':'同酬','V':'同酬换位','P':'奖励共有邻居','M':'惩罚共有邻居'}
    lines=['# 断口是按过去、按顺序，还是按奖励接回的','',
           '[断口原理与对称性](SHADOW.md) · [全部操作](live/README.md) · [逐项数据](repairs.json) · [两个相反的过去](../../fieldnotes/149-minimum.md)','',
           f"同酬时，保留其余关系接回 {frac(ua)}，重接后 {frac(ub)}。原组减重接组为 {ua['old']-ub['old']:+} 次。"
           f"换位平衡后，始终左一接右一、左二接右二，每组恰好会对 24 次。这种按列连接在同酬组实际出现 {m['straight']}/{m['n']}。",'',
           '原来两条记 X，另一种接法记 Y。两套都不在面板上。四个端口由实验固定，每侧两个，一一连接时只有两种可行接法。每次均换新人。','',
           '## 同酬与调换印刷顺序','',
           '| 其余关系 | U 回到 X | 换位 V 回到 X | 均回 X | 均去 Y | 均按同列 | 均按交叉 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for a,name in [('A','保留'),('B','重接')]:
        q=Counter(data['public'][a]['flat'])
        lines.append(f"| {name} | {frac(s[a+'-U'])} | {frac(s[a+'-V'])} | {q['XX']} | {q['YY']} | {q['straight']} | {q['cross']} |")
    lines+=['','把印刷顺序对调后，按同列连接会让实际接法反过来。两次选择都追随展示次序，不能说同一个人改变主意。','',
            '## 同断口同顺序，只改变其余邻居','',
            '| 任务 | A、B 均回 X | 仅 A 回 X | 仅 B 回 X | 均去 Y | 有放弃 |',
            '|---|---:|---:|---:|---:|---:|']
    for k,z in data['contrast'].items():
        lines.append(f"| {title[k]} | {z['XX']} | {z['XY']} | {z['YX']} | {z['YY']} | {z['pass']} |")
    lines+=['','## 让共同邻居有利或有害','',
            f"两种接法分数不相等的 {p['strict']} 次中，实际拿到较高分 {p['best']} 次。相等时不把随便选一个的满分算作追随奖励。"
            '“可互换”指匿名图中存在保持左右两侧成员集合的对称置换，可以互换 X 和 Y。其余只意味着可以区分，不代表知道哪一边是过去。','',
            '| 条件 | 旧边 X | 若 X 共有邻居较多 | 若一样 | 若 X 较少 | 可互换 | 不能互换 | 严格较高 / 有高低 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,name in [('UV','同酬'),('P',title['P']),('M',title['M'])]:
        for a in 'AB':
            q=s[a+'-'+k]
            vals=' | '.join(frac(q[l]) for l in ('plus','zero','minus','sym','resolved'))
            lines.append(f"| {a} {name} | {frac(q)} | {vals} | {q['best']}/{q['strict']} |")
    lines+=['','## 同酬结果按地块和分配型号分开','',
            '| 组 | 原关系回 X | 重接后回 X | 原关系按列 | 重接后按列 |',
            '|---|---:|---:|---:|---:|']
    for k,(a,z) in list(data['by_block'].items())+list(data['by_model'].items()):
        lines.append(f"| {k} | {frac(a)} | {frac(z)} | {a['straight']} | {z['straight']} |")
    lines+=['','## 全部 48 个断口场景','',
            '差值为 X 比 Y 多几个共同旧邻居。U 和 V 的得分不使用这个差。每个字母链接到单次面板、有效试算和交件。','',
            '| 地块种子组 | X | Y | 差 | 可互换 | 同酬 | 换位 | 奖励 | 惩罚 |',
            '|---|---|---|---:|---|---|---|---|---|']
    for b,r in w.PAIRS:
        for a in w.ARMS:
            visits=[d[w.key(b,r,t,a)] for t in 'UVPM']
            q=visits[0]
            cells=' | '.join(f"[{t['choice']}](live/{t['id']}.md)" for t in visits)
            lines.append(f"| {b}-{r}{a} | {q['old']} | {q['foil']} | {q['delta']:+} | "
                         f"{'是' if q['sym'] else '否'} | {cells} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    h=pages.replay(strict=False)
    verify.audit(h,strict=False)
    data=analyze(h)
    print(dump(data['public']))
    print(dump(data['contrast']))
    if '--partial' not in sys.argv:
        require(len(data['rows'])==192,'unfinished repairs')
        rr.write_files({'repairs.json':dump(data)+'\n','REPAIR.md':note(data)},'--write' in sys.argv)
