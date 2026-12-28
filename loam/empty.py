"""Local decomposition of a real action. Exact over equal-size dry positions, no model calls."""
from fractions import Fraction
from math import comb
import sys
from . import book,world,report
from .surface import require


def choose(n,k):
    return comb(n,k) if 0<=k<=n else 0


def prefix(order,known,random_set,take,quota,target):
    """Mean count in target among the first quota eligible cells in the given order.

    All known cells are eligible. A uniformly random subset of random_set is also eligible.
    """
    require(not known&random_set and 0<=take<=len(random_set) and 0<=quota<=len(known)+take,
            'invalid random eligibility')
    if not quota:
        return Fraction(0)
    size=len(random_set)
    left=0
    fixed=0
    numerator=0
    for i in order:
        flexible=int(i in random_set)
        if fixed>=quota:
            break
        if i in target and (flexible or i in known):
            # j eligible flexible cells earlier, this cell itself if flexible, all others later.
            numerator+=sum(choose(left,j)*choose(size-left-flexible,take-j-flexible)
                           for j in range(min(left,take-flexible,quota-fixed-1)+1))
        left+=flexible
        fixed+=i in known
    return Fraction(numerator,comb(size,take))


def expectation(order,arm,visible,hit,e,target,quota=18):
    """Expected founder yield when unproductive openings alone are randomized."""
    require(len(set(order))==len(order) and arm in ('P','D'),'bad intervention')
    universe=set(order)
    require(hit<=visible<=universe and target<=universe,'bad partition')
    dry=universe-visible
    require(0<=e<=len(dry) and 0<=quota<=len(universe),'bad sample size')
    fixed,n=(hit,e) if arm=='P' else (visible-hit,len(dry)-e)
    first=min(quota,len(fixed)+n)
    result=prefix(order,fixed,dry,n,first,target)
    if first<quota:
        result+=prefix(order,visible-fixed,dry,len(dry)-n,quota-first,target)
    return result


def split(h,s,arm):
    f,p,k=[world.key(s,g,arm if g else 'F') for g in range(3)]
    target=set(h[f]['answer']['picks'])
    chosen=set(h[p]['answer']['picks'])
    visible=set(h[p]['view']['fruit'])
    hit=chosen&visible
    empty=chosen-visible
    require(chosen==hit|empty and not hit&empty,'bad split')
    rain=world.rain(s,2)
    def crop(cells):
        return world.field(s,2,arm,cells)
    a,b,c,d=[len(target&set(crop(v))) for v in (set(),hit,empty,chosen)]
    require(crop(chosen)==h[k]['view']['fruit'] and d==h[k]['inside'],'observed yield mismatch')
    avg=expectation(rain,arm,visible,hit,len(empty),target)
    hpart=Fraction(b-a+d-c,2)
    epart=Fraction(c-a+d-b,2)
    require(hpart+epart==d-a and 0<=avg<=min(len(target),18),'invalid decomposition')
    return dict(seed=s,id=k,arm=arm,hit=len(hit),empty=len(empty),neutral=a,only_hit=b,
                only_empty=c,both=d,expected=avg,gain=d-a,after_hit=d-b,
                position=d-avg,amount=avg-b,hit_credit=hpart,empty_credit=epart)


def rows(h,seeds):
    return [split(h,s,arm) for s in seeds for arm in 'PD']


def signs(vs):
    return ' / '.join(str(sum(test(x) for x in vs)) for test in (lambda x:x>0,lambda x:x<0,lambda x:x==0))


def fmt(v):
    return str(int(v)) if int(v)==v else f'{float(v):.3f}'


def summary(h,which):
    early=tuple(range(16,24))+tuple(range(8))
    late=tuple(range(8,16))+tuple(range(24,32))
    scopes={'early':early,'late':late,'all':early+late}
    values=rows(h,scopes[which])
    tag={'early':'先看的 16 块','late':'另 16 块','all':'全部 32 块'}[which]
    lines=[f'# 空采留下了多少影响 · {tag}','',
           '[提出问题时的约定](../../fieldnotes/028-only-fruit.md) · [等量换位的精确计算](../empty.py) · [小世界穷举核对](../test_empty.py)','',
           '数字均为首代程序能采到的果子数。固定第二次继任的天气。前代实际得果的开格为 H，实际采空的开格为 E。均匀换位保留 H 和 E 的格数，只在上代所有无果的位置重新挑选 E。由后代重写原式的次数另查原报告。','',
           '| 路 | 地块 | 多采总数 | 只留 H 相对放弃 | 保留 H 后加 E | 其中数量贡献 | 其中位置贡献 | 平均分摊给 H | 平均分摊给 E |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for arm in 'PD':
        z=[v for v in values if v['arm']==arm]
        gain=sum(v['gain'] for v in z)
        def total(k):
            return sum(v[k] for v in z)
        nums=[len(z),gain,total('only_hit')-total('neutral'),total('after_hit'),total('amount'),
              total('position'),total('hit_credit'),total('empty_credit')]
        require(nums[2]+nums[3]==nums[1] and nums[4]+nums[5]==nums[3] and nums[6]+nums[7]==nums[1],
                'inconsistent totals')
        lines.append(f'| {arm} | '+' | '.join(map(fmt,nums))+' |')
    lines+=['','前两个分解按先 H 再 E 算。数量是把 E 均匀换位后相对只留 H 预计增加多少。位置是实际 E 比等量换位的期望多多少。最后两列另按两种加入顺序平均分摊，列的是各地块分摊后的合计。两种分解不能再相加。','',
            '| 路 | 比放弃多 / 少 / 同 | 加 E 后多 / 少 / 同 | 位置优于 / 低于 / 等于均匀换位 | 实际没有空采的前代 |',
            '|---|---:|---:|---:|---:|']
    for arm in 'PD':
        z=[v for v in values if v['arm']==arm]
        parts=[signs([v[k] for v in z]) for k in ('gain','after_hit','position')]
        lines.append(f'| {arm} | '+' | '.join(parts)+f" | {sum(not v['empty'] for v in z)} |")
    lines+=['','## 每块地的反事实','',
            'H 格、E 格列为第一位继任者开格的数量。后面的数都用首代程序评估第二位的地面。位置差是实际减换位期望。','',
            '| 第二位 | H 格 | E 格 | 放弃 | 仅 H | 仅 E | 实际 | 换位期望 | 位置差 | 分摊 H | 分摊 E |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for v in values:
        cells=[fmt(v[k]) for k in ('hit','empty','neutral','only_hit','only_empty','both',
                                    'expected','position','hit_credit','empty_credit')]
        lines.append(f"| {report.line(v['id'])} | "+' | '.join(cells)+' |')
    lines+=['','## 如何做到不抽样','',
            '从同一天气的第一格往后走。优先区由必选格和随机候选格组成。轮到某格时，若它必须入选，就数有多少种等量选择使前面已有的优先格少于名额。若它本身也是候选，先留一个名额给它。前后可选方法数用组合数相乘，合计后除以所有等量方案数。优先区不足 18 时，用同样方法在剩余格子里补足。首代区域每个格子的概率相加就是期望。计算全程用分数，表格显示时才舍入。','',
            '换位后的开格是环境干预，可能无法用采集盘允许的短式单独写出。这里的均匀换位也不是模型在没有记忆时会如何行动的经验分布。','',
            f'运行 `python3 -B -m loam.empty {which}` 可重算。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
