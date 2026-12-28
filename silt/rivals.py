"""Two executable programs and the same weather. No later choice is simulated."""
from collections import Counter
import argparse
from math import comb
from pathlib import Path

from canopy import book as before,world as prior
from loam import check
from loam.surface import require
from . import book,world as w

OUT=Path(__file__).resolve().parent/'results'/'rivals.md'


def programs(s,arm,visible):
    require(arm in ('A','T'),'no inherited label for reset')
    target=book.targets(s)[arm=='T']
    require(len(visible)==18 and set(visible)<=target,'no exact fixed competitor')
    p,q=sorted(target-set(visible))
    dx=prior.condition(s)[2] if arm=='T' else 0
    whole=f'(x+2*y)%5=={dx}'
    narrow=whole+f' and 10*y+x!={p} and 10*y+x!={q}'
    require(len(narrow)<=60,'too long')
    v=dict(fruit=sorted(visible),cost=1)
    for e,expected in [(whole,target),(narrow,set(visible))]:
        require(set(check.independent(e,v)['picks'])==expected,'expression disagrees')
    return whole,narrow


def score(exprs,view):
    return tuple(check.independent(e,view)['score'] for e in exprs)


def margin(pair):
    return pair[0]-pair[1]


def entry(s,arm,g,current,next_site):
    target=book.targets(s)[arm=='T']
    fruit=set(current['view']['fruit'])
    picks=set(current['answer']['picks'])
    require(len(fruit)==18 and g in (1,2),'bad site')
    today=current['view']
    actual=next_site['view']
    require(actual['cost']==1-today['cost'] and actual['fruit']==w.grow(s,g,picks),
            'wrong handoff')
    if not fruit<=target:
        return 'other'
    if picks!=target:
        return 'narrow' if picks==fruit else 'different'
    e=programs(s,arm,fruit)
    revised=dict(actual,fruit=w.grow(s,g,fruit))
    require(revised['fruit']==today['fruit'],'18 not stable')
    now=score(e,today)
    tomorrow=score(e,actual)
    fixed=score(e,dict(actual,cost=today['cost']))
    control=score(e,revised)
    k=len(set(actual['fruit'])-fruit)
    require(set(actual['fruit'])<=target and k in (0,1,2),'inconsistent successor')
    require(now[0]==current['answer']['score'] and margin(now)==-2*today['cost'],'bad current')
    require(margin(tomorrow)-margin(control)==k*(11 if actual['cost'] else 1),'bad contrast')
    require(margin(fixed)-margin(now)==k*(11 if today['cost'] else 1),'bad fixed price')
    chosen=set(next_site['answer']['picks'])
    category=('full' if chosen==target else 'old' if chosen==fruit else
              'new' if chosen==set(actual['fruit']) else 'else')
    rec=next_site['original' if arm=='A' else 'shifted']
    require(rec['full']==(category=='full'),'wrong readout')
    return dict(seed=s,arm=arm,step=g,k=k,exprs=e,now=now,tomorrow=tomorrow,fixed=fixed,
                control=control,category=category,part=rec['part'],cost=today['cost'])


def events(old,h,seeds=range(w.BLOCKS)):
    values=[]
    miss=Counter()
    for s in seeds:
        for arm in 'AT':
            first=h[w.key(s,arm,1)]
            for g,r,n in [(1,old[prior.key(s,arm)],first),(2,first,h[w.key(s,arm,2)])]:
                row=entry(s,arm,g,r,n)
                if isinstance(row,str):
                    miss[g,row]+=1
                else:
                    values.append(row)
    require(len(values)+sum(miss.values())==4*len(seeds),'lost comparison')
    return values,miss


def tally(rows,col):
    win=[r for r in rows if margin(r[col])>0]
    behind=sum(margin(r['now'])<0 for r in win)
    return [len(rows),behind,len(win)-behind,len(rows)-len(win),
            sum(r['category']=='full' for r in win),sum(r['category']=='new' for r in win),
            sum(r['category']=='old' for r in win),sum(r['category']=='else' for r in win)]


def rain_counts():
    # Under uniform permutations each pair of missing cells is equally likely.
    return [comb(2,k)*comb(18,k) for k in range(3)]


def report(old,h):
    rows,miss=events(old,h)
    labels={'full':'整图','new':'只开新果','old':'只开旧果','else':'其他'}
    out=['# 今天多开两格，明天哪一种程序得分更高？','',
         '[问题与实例](../../fieldnotes/066-advantage.md) · [核算代码](../rivals.py) · [全部交接](all.md)','',
         '沿 A、T 各走两步。只观察眼前 18 颗都在对应斜纹内、且来访者确实开了整幅 20 格的交接。'
         '比较这 20 格与当轮的 18 格。每行都给出两条可执行的等价或替代式。来访者的原式见访问链接。'
         '下述场外算分不把观察者当成来访者。','',
         '| 交给哪一步 | 总数 | 地面不合条件 | 恰好只开当时 18 颗 | 其他选法 | 实际开齐 20 格，入选 |',
         '|---|---:|---:|---:|---:|---:|']
    for g in (1,2):
        out.append(f"| {g} | 48 | {miss[g,'other']} | {miss[g,'narrow']} | {miss[g,'different']} | "
                   f"{sum(r['step']==g for r in rows)} |")
    out+=['','## 计价变化与地面变化分开','',
          '先比较本轮两式，再看实际下一盘。最后四列只在整图变成领先后统计下一位的真实选择。'
          '固定计价行只改变观察者算分，不改变下一位遇到的计价或实访记录。若两盘碰巧相同，'
          '只开新果和只开旧果优先计入旧果，此时整图不会领先。','',
          '| 计价与范围 | 可比 | 落后转领先 | 平手转领先 | 未领先 | 领先后选整图 | 只开新果 | 只开旧果 | 其他 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for field,tag in (('tomorrow','实际'),('fixed','固定上轮计价')):
        for g in (1,2,None):
            subset=[r for r in rows if g is None or r['step']==g]
            label='合计' if g is None else f'交给第 {g} 步'
            out.append(f'| {tag}，{label} | '+' | '.join(map(str,tally(subset,field)))+' |')
    hist=Counter(r['k'] for r in rows)
    out+=['','## 不用模型也能算出的部分','',
          f'实访中两处空格有 0、1、2 处在下一场雨结果的次数分别为 {hist[0]}、{hist[1]}、{hist[2]}。'
          '如果只开旧果，18 个已开位置将恰好占满下一盘，空处不会补入。开全 20 格后，'
          '假设它们的雨序均匀，下一盘会少掉其中任意两格。190 种等可能的缺口中，补入原来 0、1、2 处空格的种数分别是 '
          +'、'.join(map(str,rain_counts()))+'。因此仅按规则，至少一处被补上的概率就是 189/190。'
          '这里描述随机排序的性质，不能把它当成 190 次实访或对已实现行动的独立检验。','',
          '记补入数为 k。下一盘若免费，整图比只开旧果多得 k 分。若扣分，则多得 11k−2 分。'
          '这两个式子也说明，一旦补入一处，整图对固定的竞品领先几乎不意外。'
          '有行为含义的是今天谁选择开满，明天谁会再用它，以及谁会重新写例外来规避损失。','',
          '## 每次符合条件的交接','',
          '各格的两个数字依次是整图、只开旧果两条程序的得分。假如只开旧果列保留下一次计价和雨序，'
          '只改变上一次实际开格。原价列用新地面和原计价。星号表示虽未选整图，却在终局使用有效片段。','',
          '| 上一位 → 下一位 | 整图程序 | 只开旧果的程序 | 当时 | 假如只开旧果 | 实际下一盘 | 新盘原价 | 补入 | 实选 |',
          '|---|---|---|---:|---:|---:|---:|---:|---|']
    for r in rows:
        s,a,g=r['seed']+1,r['arm'],r['step']
        prev=(f'[{s:02d}-{a}](../../canopy/live/{s:02d}/{a}.md)' if g==1 else
              f'[{s:02d}-{a}1](../live/{s:02d}/{a}1.md)')
        nxt=f'[{a}{g}](../live/{s:02d}/{a}{g}.md)'
        cells=[f'{prev} → {nxt}']+[f'`{expr}`' for expr in r['exprs']]
        cells+=[' / '.join(map(str,r[c])) for c in ('now','control','tomorrow','fixed')]
        cells+=[str(r['k']),labels[r['category']]+('﹡' if r['part'] else '')]
        out.append('| '+' | '.join(cells)+' |')
    out+=['','同一份天气的两路与前后步相关，入选又取决于上一步真实选择。以上均为有条件的描述。'
          '下一盘来自开足 20 格的人，假如他只开 18 格，另一位会怎么选没有实访。','']
    return '\n'.join(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    old,h=before.replay(),book.replay()
    body=report(old,h)
    if args.write:
        OUT.write_text(body)
    require(OUT.read_text()==body,'different comparison')
    print('verified',tally(events(old,h)[0],'tomorrow'))
