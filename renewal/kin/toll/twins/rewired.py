"""Can the rewired control separate changed groupings from a moved cycle?"""
import sys
from . import world as w, cycles, readout as rd, origins as o, symmetry
from .surface import dump, require


def enumerate_panels(b):
    a=w.damage(b,'R','F')
    s=w.damage(b,'R','S')
    anchor=cycles.option(a)
    baseline=set(o.fits(a['red'],a['blue']))
    options=[]
    count=0
    for ls in o.pairings(sorted(''.join(a['red']))):
        count+=1
        alternate=o.fits(ls,a['blue'])
        if (len(alternate)!=2 or baseline.intersection(alternate) or
                o.shape(ls,a['blue'])!=o.shape(a['red'],a['blue'])):
            continue
        edge,span=cycles.option(dict(red=ls,blue=a['blue']))
        options.append(dict(red=ls,changes=len(set(ls)-set(a['red'])),fits=list(alternate),
                            closing=edge,span=span,moved=edge!=anchor[0],actual=ls==s['red']))
    minimum=min(choice['changes'] for choice in options)
    least=[row for row in options if row['changes']==minimum]
    require(count==105 and sum(x['actual'] for x in least)==1,'rewire search')
    return dict(seed=b,n=count,opening=anchor[0],length=anchor[1],minimum=minimum,
                same=cycles.option(s)==anchor,eligible=len(options),minimal=len(least),
                move_any=sum(t['moved'] for t in options),move_least=sum(t['moved'] for t in least),
                cases=options)


def panels():
    return [enumerate_panels(b) for b in o.MAIN]


def audit(rows):
    lines=['# 红线重接时，还有哪一点没有改变','',
           '[重接算法](origins.py) · [单独复查](rewired.py) · [列出每种替换](rewired.json)','',
           '主组 F 和 S 的蓝线与蓝线空口完全相同。S 只改红线，要求现存十个端口各自的红蓝度数和整张图的同构类型不动，两个全保分组都要换掉。事前的办法还要求在合格集合里尽可能少改红线。','',
           '| 组 | 闭环线 | 旧路径步数 | 换红线总数 | 合格 | 能移动闭环线 | 最少改几条 | 满足最少 | 最少且能移动 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        lines.append(rd.tab([row[k] for k in ('seed','opening','length','n','eligible','move_any','minimum',
                                               'minimal','move_least')]))
    lines+=['','各组按八个已有红线端口重配，每组 105 种，含原图。七组中各有六种合格做法能把闭环线移走，但必须多改红线。其余十一组即使不要求最小改动也移不走。按照本次选取方法，十八组闭环端点和原来连接它们的路径长度都没有改。','',
            '所以，S 可用来检验分组是否跟随当前红线，不能拿它来分辨某人是在跟随闭环的位置还是一直选相同的端口。这里列出的其他重接没有派新访客。','']
    return '\n'.join(lines)


def files():
    d=panels()
    require(sum(v['same'] for v in d)==18 and sum(v['move_any']>0 for v in d)==7 and
            sum(v['move_any'] for v in d)==42 and not any(v['move_least'] for v in d),'different candidates')
    return {'REWIRED.md':audit(d),'rewired.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(),'--write' in sys.argv)
