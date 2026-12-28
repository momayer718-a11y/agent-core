"""Fixed versus fresh names under three purely mechanical responses to the same contact lists."""
from collections import Counter,deque
from fractions import Fraction
import sys

from . import world as w, theory, first, prefix
from .surface import dump,require

NAMES={'five':'只写清单头五个字符','early':'前两对加最早没写过的一件','lone':'前两对加较早落单的一件'}
ALPHABET=w.ABC[3]
CELLS=[''.join(map(str,x)) for x in theory.CELLS]
GOAL='01234'


def ordered(letters):
    return ''.join(sorted(letters if '0' in letters else set(ALPHABET)-set(letters)))


def matrices():
    out={tag:{s:Counter() for s in CELLS} for tag in NAMES}
    for contacts in theory.all_matchings():
        words=w.print_edges(contacts,ALPHABET)
        answers=prefix.templates(words,ALPHABET)
        parents=theory.candidates(contacts)
        for tag,ans in zip(NAMES,answers,strict=True):
            dest=ordered(ans)
            for parent in parents:
                out[tag][''.join(map(str,parent))][dest]+=1
    for m in out.values():
        require(len(m)==126 and all(sum(r.values())==225 for r in m.values()),'row sum')
    return out


def reachable(m):
    distances=Counter()
    seen={}
    for src in m:
        dist={}
        q=deque([(src,0)])
        while q:
            v,i=q.popleft()
            for dest in m[v]:
                if dest not in dist:
                    dist[dest]=i+1
                    q.append((dest,i+1))
        distances.update(dist.values())
        seen[src]=set(dist)
    return dict(shortest=dict(distances),reachable=sum(distances.values()),
                reachable_self=sum(x in seen[x] for x in m),
                mutual_other=sum(x in seen[y] and y!=x for x in m for y in seen[x]))


def fixed(m):
    incoming=sum(m.values(),Counter())
    to_goal=Counter(row[GOAL] for x,row in m.items() if x!=GOAL)
    return dict(destinations=len(incoming),self_once=sum(row[x]>0 for x,row in m.items()),
                absorbing=[x for x,row in m.items() if row[x]==225],
                to_goal=dict(to_goal),**reachable(m))


def multiply(a,b):
    out={}
    for start in a:
        row=Counter()
        for k,n in a[start].items():
            for end,r in b[k].items():
                row[end]+=n*r
        out[start]=row
    return out


def powers(m):
    rows=[]
    a=m
    for n in range(1,5):
        if n>1:
            a=multiply(a,m)
        denom=225**n
        require(all(sum(row.values())==denom for row in a.values()),'missing paths')
        lo=min((a[x][y],x,y) for x in CELLS for y in CELLS)
        hi=max((a[x][y],x,y) for x in CELLS for y in CELLS)
        rows.append(dict(n=n,positive=sum(map(len,a.values())),
                         self_cases=sum(a[x][x]>0 for x in a),total=denom,
                         min=lo,max=hi,back_to_first=a[GOAL][GOAL]))
    return rows


def fresh():
    # Random relabelling conditional on a hidden matching. Its automorphisms
    # act transitively on 6 perfect answers and separately on 24 one-split answers.
    counts=prefix.baseline()
    p=Fraction(counts['same'],4725)
    require(p==Fraction(2,5),'ambiguous cases')
    perfect=[Fraction(1,6),Fraction(1,150),Fraction(1,150)]
    partial=[Fraction(0),Fraction(1,75),Fraction(1,150)]
    mixed=[a*(1-p)+b*p for a,b in zip(perfect,partial,strict=True)]
    results={}
    for name,row in [('lone',perfect),('five',partial),('early',mixed)]:
        require(sum(q*n for q,n in zip(row,[1,25,100],strict=True))==1,'renamed row')
        back=sum(q*q*n for q,n in zip(row,[1,25,100],strict=True))
        results[name]=dict(each=list(map(str,row)),after_two=str(back),interrupted=str(back-row[0]**2))
    return results


def gather():
    a=matrices()
    d={name:fixed(table) for name,table in a.items()}
    steps=powers(a['five'])
    require(d['lone']['to_goal']=={9:125} and d['lone']['absorbing']==[GOAL],'not absorbing')
    require(d['five']['self_once']==0 and steps[-1]['positive']==126**2,'missing round trip')
    require(a['five'][GOAL]['01235']==a['five']['01235'][GOAL]==36,'two-step witness')
    require(d['early']['absorbing']==[GOAL] and min(d['early']['to_goal'])==9,'early check')
    return dict(fixed=d,steps=steps,fresh=fresh(),transitions=a)


def note(d):
    t=first.tab
    out=['# 一个永远不会接对的写法，能把每一段过去带回来吗','',
         '[提出问题和初算的时点](../../../fieldnotes/252-two-habits.md) · [程序](habits.py) · [全部转移计数](habits.json) · [从分组出发再查一次](test_habits.py)','',
         '**这是数学对照。** 在实际动作里发现几种相似写法后，试着让一条写法永远接手。这里没有新增访客。真实试验每代换名，只有两次交接。这里先让十件一直沿用原编号，每轮独立均匀取槽内四对。没有人决定要保存旧分组。','',
         '## 两次错误恰好撤销彼此','',
         '写其中一组，余下五件自动在另一组。让下一班把四对连成一串，取开头五个字符。','',
         '| 前人分组 | 压出的四对 | 后人分组 | 被拆开的一对 | 后人得分 |',
         '|---|---|---|---|---:|',
         '| 01234 | 01 23 56 78 | 01235 | 56 | 23 / 24 |',
         '| 01235 | 01 23 46 78 | 01234 | 46 | 23 / 24 |','',
         '写到第五个字符就会把第三对拆开。前人每对都在同一组，所以不会一次接对。两次却能精确回到第一份分组。两步各自都有 36/225 种压法能达到表中的指定下一站。','',
         '## 将所有 126 种起点和终点逐一配对','',
         '每组各选一个落单工件，其余四件两两接触。每个分组有 15 × 15 种等可能清单。先用所有 4,725 张清单找出各自六个可能来源，反过来得到每个来源的 225 次转移。每一张清单都按对内从小到大、对间从小到大排列。','',
         '| 持续使用的写法 | 一步后可见的分组 | 能原样接一回 | 任何压法都不动 | 能走通的有序起终点 | 不同起终点可双向走通 |',
         '|---|---:|---:|---|---:|---:|']
    for k in ('lone','early','five'):
        v=d['fixed'][k]
        out.append(t([NAMES[k],v['destinations'],v['self_once'],', '.join(v['absorbing']) or '无',
                      v['reachable'],v['mutual_other']]))
    out+=['','“落单”是清单里一次都没出现的工件。“没写过”只检查已经填进答案的四件。起终点有序，共 15,876 对，含 126 对同起同终。至少走一步才计入。双向一栏排除同起同终，分母 15,750。','',
          '### 每次都拿满分的写法','',
          '取前两对和较早落单的工件。若上一班是 01234，字典序前两对全来自 01234，较早落单的一件也在其中。225 种清单都会写回 01234。若上一班是其余任意分组，恰好 9 种压法也与 01234 相容。遇到它们，同一个写法必然把 01234 写出来。','',
          '因此，固定名字且独立均匀抽压痕，从任一其他分组开始，每轮有 1/25 的机会进入 01234。进入后再也出不来。','',
          '~~~text','n 轮内到达 01234 的概率 = 1 − (24/25)^n','首次到达所需轮数的期望 = 25','~~~','',
          '起点甚至可以从未出现过 01234。只把编号对应关系永久换一次，就能让任意指定的五件占据前五个位置。第二种写法也有同一个稳定分组，从任一其他分组一步进入的机会至少是 9/225。','',
          '### 每次都少一分的写法','',
          '| 恰走几步 | 可达起终点 / 15,876 | 能回到自身的起点 | 最小路径数 | 最大路径数 | 每个起点的等可能路径总数 |',
          '|---:|---:|---:|---:|---:|---:|']
    for r in d['steps']:
        out.append(t([r['n'],r['positive'],r['self_cases'],f"{r['min'][0]:,}",f"{r['max'][0]:,}",f"{r['total']:,}"]))
    a=d['steps'][-1]
    small,x,y=a['min']
    high,s,u=a['max']
    out+=['',f"固定名字、始终写清单头五个字符，恰走四步就能从任一分组抵达任一分组。最难的一条（如 {x} 到 {y}）概率只有 {small/a['total']:.8%}，最容易的一条（如 {s} 到 {u}）为 {high/a['total']:.4%}。可达远不等于一定回来。",'',
          '只用上次的转移次数乘下一次的转移次数，经所有中间分组相加。同一终局可以从所有过去产生。如果只看最后一次重现，无法由此指定哪一条历史一直延续。','',
          '## 把名字每次独立打乱','',
          '这里连实际试验预先抽好的具体名字也不用，每轮独立均匀重命名。下表中的目标始终追踪物件身份。换一对、两对分别有 25、100 个不同目标，列的是到达其中某一个指定目标的概率。','',
          '| 写法 | 一步原样 | 一步换一对 | 一步换两对 | 两步回到自己 | 其中隔代重现 |',
          '|---|---:|---:|---:|---:|---:|']
    for k in ('lone','early','five'):
        v=d['fresh'][k]
        out.append(t([NAMES[k],*v['each'],v['after_two'],v['interrupted']]))
    out+=['','每轮换名时，对一张固定清单，可以对调四对的位置、交换每对的两件、交换两件落单。这些置换把六种满分答案彼此连通，也把恰拆一对的 24 种答案彼此连通。每种得分内等可能。','',
          '[全部接触计数](THEORY.md)中，换一对与换两对的指定分组各有 9 张清单保全四对，恰保三对的分别有 72、36 张。于是少一分写法的两个概率分别是 72/(225 × 24) 和 36/(225 × 24)。补最早没写过的一件，4,725 张显示清单中有 1,890 张等于写头五个字符，其余等于取落单。两步回到自己只需把各个来回概率相乘再相加，扣掉两次原样才是隔代重现。','',
          '**限制。** 这些写法由观察者选定。若每一步都改用别的写法、不同规则抽接触，或沿用同一个固定转盘，以上长期计算就不能照用。没有据此认定谁愿意付出代价。','']
    return '\n'.join(out)


def files():
    d=gather()
    return {'HABITS.md':note(d),'habits.json':dump(d)+'\n'}


if __name__=='__main__':
    theory.save(files(),'--write' in sys.argv)
