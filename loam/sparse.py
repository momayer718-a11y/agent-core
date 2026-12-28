"""Do originally empty positions persist more often? Keep common support visible."""
from fractions import Fraction
from . import book,continuity,world
from .surface import require


def compare(h):
    data=[]
    for s in range(32):
        a,b=[continuity.follow(h,s,'P',wet) for wet in (True,False)]
        data.append((s+1,a['steps'][0][0],len(a['last']),b['steps'][0][0],len(b['last'])))
    return data


def rate(k,n):
    return f'{k}/{n}（{k/n:.2%}）' if n else '无分母'


def summary(h):
    data=compare(h)
    sparse=[r for r in data if len(world.original(r[0]-1))==18]
    lines=['# 首代空开的位置，真的比首代采到的位置更容易连续存在吗？','',
           '[连续的定义和全部坐标](continuity.md) · [逐块计算](../sparse.py)','',
           '这里只看繁殖线。每个首代的全部开格是分母。分子要求该位置随后四轮都长果、四人都采到。横跨所有地块的比例会让开格多的首代得到更大的权重。','',
           '| 样本 | 首代有果 | 首代无果 |','|---|---:|---:|']
    for label,group in [('全部 32',data),('满盘 16',[r for r in data if r not in sparse]),
                        ('稀疏 16',sparse),('稀疏中再剔除 22 和 30',[r for r in sparse if r[0] not in (22,30)])]:
        n,hits,m,dry=map(sum,zip(*(r[1:] for r in group)))
        lines.append(f'| {label} | {rate(hits,n)} | {rate(dry,m)} |')
    lines+=['','22 和 30 是按连续数量选出的两个突出例子。去掉它们仅为观察集中程度。未把删后数字用作事前检验。','',
            '## 只在各自的稀疏开局内部比较','',
            '| 地块 | 有果连续 / 初始 | 无果连续 / 初始 | 无果比例减有果比例，百分点 |',
            '|---|---:|---:|---:|']
    diffs=[]
    for s,n,hits,m,dry in sparse:
        require(m>0 and n>0,'no within-site comparison')
        diff=Fraction(dry,m)-Fraction(hits,n)
        diffs.append(diff)
        lines.append(f'| [{s:02}](../live/{s:02}/F0.md) | {rate(hits,n)} | {rate(dry,m)} | {100*float(diff):+.2f} |')
    lines.extend(['',f'每块等权。无果比例较高 {sum(d>0 for d in diffs)} 块、较低 {sum(d<0 for d in diffs)} 块、相同 {diffs.count(0)} 块。平均差 {float(sum(diffs)/len(diffs))*100:+.3f} 个百分点。','',
                  '开局果子数、采法和开格几何都没有随机分配给有果或无果的位置。果子现在是否存在可以核实。来访者没有提交关于过去的断言，不能把一次空采直接视为错误信念。'])
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    print(summary(book.replay()),end='')
