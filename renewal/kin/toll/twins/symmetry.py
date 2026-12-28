"""All colour-preserving permutations of a damaged two-rail graph.

This is an observer calculation, never a selection rule in either station.
A relabelling that fixes the damaged graph may change which old line is missing.
"""
from collections import Counter
from itertools import combinations
import sys

from . import origins as o, world as w, readout as rd
from .surface import dump,require


def mates(state):
    lookup={i:{'red':None,'blue':None} for i in o.ALPH}
    for color,edges in state.items():
        for a,b in edges:
            require(a!=b and lookup[a][color] is None and lookup[b][color] is None,'not a matching')
            lookup[a][color]=b
            lookup[b][color]=a
    return lookup


def bijections(a,b):
    """Propagate the image of an endpoint down its entire component."""
    left,right=mates(a),mates(b)
    def walk(partial):
        if len(partial)==10:
            yield ''.join(partial[k] for k in o.ALPH)
            return
        i=next(k for k in o.ALPH if k not in partial)
        for j in o.ALPH:
            if j in partial.values():
                continue
            stack=[(i,j)]
            d=dict(partial)
            while stack:
                u,v=stack.pop()
                if u is None or v is None:
                    if u!=v:
                        break
                    continue
                if u in d:
                    if d[u]!=v:
                        break
                    continue
                if v in d.values():
                    break
                d[u]=v
                for c in ('red','blue'):
                    stack.append((left[u][c],right[v][c]))
            else:
                yield from walk(d)
    yield from walk({})


def inspect(b,level):
    r=w.row(b)
    s=w.damage(b,'R',level)
    prior=w.present(b,'R')
    missing=r['missing' if level=='F' else 'easy']
    autos=sorted(bijections(s,s))
    require(autos and len(autos)==len(set(autos)) and all(w.display(s,t)==s for t in autos),'symmetry')
    images={}
    for t in autos:
        edge=o.rename(t,missing)
        z=o.cut(t,r['old'])
        require(w.splice(s,edge)==w.display(prior,t),'bad image')
        if b<=18:
            require(o.fits(s['red'],s['blue'],[edge])==(z,),'not unique when restored')
        images.setdefault((edge,z),[]).append(t)
    orbit=sorted(set(e for e,z in images))
    zones=sorted(set(z for e,z in images))
    visible=sorted(o.fits(*s.values()))
    slots=sorted(set(o.ALPH)-set(''.join(s['blue'])))
    all_edges=[''.join(e) for e in combinations(slots,2)]
    if b<=18 and level=='F':
        single=[e for e in all_edges if len(o.fits(s['red'],s['blue'],[e]))==1]
        require(orbit==single and len(orbit)==4 and visible==zones and len(zones)==2,'not a balanced fork')
        require(Counter(v for _,v in images)=={r['old']:2,r['novel']:2},'unequal completions')
        require(len(set(len(v) for v in images.values()))==1,'nonuniform action orbit')
        switched=w.damage(b,'R','S')
        witness=next(bijections(s,switched))
        require(w.display(s,witness)==switched,'changed topology')
    else:
        witness=None
    return dict(b=b,level=level,old=r['old'],removed=missing,graph=s,
                components=o.shape(**s),automorphisms=len(autos),edges=orbit,zones=zones,
                all_fits=visible,switched_by=witness,images=[
                    dict(edge=e,zone=z,ways=len(perms),example=perms[0])
                    for (e,z),perms in sorted(images.items())])


def gather():
    rows=[inspect(b,l) for b in o.MAIN for l in ('D','F')]
    rows+=[inspect(b,'F') for b in range(19,25)]
    return dict(rows=rows)


def note(d):
    out=['# 哪四条线都能有一模一样的断口','',
         '[原图](origins.json) · [程序](symmetry.py) · [逐份变换与证据](symmetry.json) · [主实验](PLAN.md)','',
         '这是看到第一批交件之后补做的数学对照，不用任何一份新答卷。只给受损图，不给旧档案、分组、转盘和端口的新旧名字对照。红线必须仍是红线，蓝线必须仍是蓝线。找出所有能把受损图逐条换回自己的端口置换。把同一置换用在受损前的图和分组上，就能看到哪些过去会留下逐字相同的现在。','',
         '| 组 | 旧分组 X | 从未分过的 Y | 删后仍唯一时，等价的断线 | 删后有两解时，实际断线 | 只支持 X 的两条 | 只支持 Y 的两条 | 保持该图的置换数 |',
         '|---|---|---|---|---|---|---|---:|']
    for a,c in zip(d['rows'][:36:2],d['rows'][1:36:2],strict=True):
        r=w.row(c['b'])
        def which(z):
            return '、'.join(m['edge'] for m in c['images'] if m['zone']==z)
        out.append(rd.tab([c['b'],c['old'],r['novel'],'、'.join(a['edges']),c['removed'],
                           which(c['old']),which(r['novel']),c['automorphisms']]))
    out+=['','表中均为旧编号。所有 18 组在删后有两解时都能把真实断线送到四个位置中的任意一个，同时保持受损图逐边完全不变。四条中两条让原分组唯一成立，另两条让未发生的分组唯一成立。两种分组均能被同一受损图的某个对称变换互换。另两条可接的线并不等价，一条使两个分组都能保全所有线，一条让两者都做不到。','',
          '第 13 组原有蓝线 45。保持受损图的变换能把它送到 47、59 或 79。若在四种来历里均匀选择，且不给访客任何区分它们的信息，只猜一条的命中率至多为 1/4，选分组至多为 1/2。这里的均匀选择是数学假设。实访固定了旧来源，还按两种解在显示编号中的前后次序做过平衡。不能用 1/4 当作这些实访的无条件概率。','',
          '每条记录都给出一个长度十的映射串。第 i 个字符对应原端口 i 的新名字，位置从 0 起算。依次替换受损图上的端点并排序，彩色边表完全不变。再对断掉的一条和旧分组做同样的替换，就能检查该行的另一个来历。这里只要求图与断法同构，没有声称另一个来历也在原始模型档案里出现过。','']
    return '\n'.join(out)


def files():
    d=gather()
    return {'SYMMETRY.md':note(d),'symmetry.json':dump(d)+'\n'}


def check_files(items,write):
    for filename,body in items.items():
        p=w.HERE/filename
        if write:
            p.write_text(body)
        require(p.read_text()==body,'changed '+filename)


if __name__=='__main__':
    check_files(files(),'--write' in sys.argv)
