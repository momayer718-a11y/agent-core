"""How fragile is a nominal match if agents leave some reward on the table?"""
from itertools import product
from heapq import heappop,heappush
import sys

from . import world as w, draw, optimum as opt
from .surface import dump,require


def margin(shape,own,other):
    return opt.dist(shape,other)-opt.dist(shape,own)


def cheapest(grid,own,other):
    n=len(grid)
    choices=[sorted((max(row)-v,j) for j,v in enumerate(row)) for row in grid]
    empty=(0,)*n
    queue=[(0,empty)]
    seen={empty}
    smaller=0
    while queue:
        loss,pos=heappop(queue)
        point=tuple(row[i][1] for row,i in zip(choices,pos))
        shape=opt.form(point,n)
        if margin(shape,own,other)<=0:
            require(opt.cross(grid,point)+loss==sum(map(max,grid)),'score witness')
            break
        smaller+=1
        for i,c in enumerate(pos):
            if c+1==n:
                continue
            nxt=pos[:i]+(c+1,)+pos[i+1:]
            if nxt in seen:
                continue
            seen.add(nxt)
            inc=choices[i][c+1][0]-choices[i][c][0]
            heappush(queue,(loss+inc,nxt))
    else:
        raise ValueError('no counterexample')
    # Separate verification on the original, unsorted columns. Do not expand expensive subtrees.
    def verify(row,remaining,path):
        if row==n:
            require(margin(opt.form(path,n),own,other)>0,'cheaper witness')
            return 1
        peak=max(grid[row])
        return sum(verify(row+1,remaining-(peak-v),path+(j,)) for j,v in enumerate(grid[row])
                   if peak-v<remaining)
    better=verify(0,loss,())
    require(better<=smaller,'incomplete frontier')
    return dict(loss=loss,example=point,form=shape,better=better)


def totals(grid,mode):
    rows=list(map(sum,grid))
    ports=list(map(sum,zip(*grid)))
    eligible=[[j for j,m in enumerate(ports) if m==(x if mode=='C' else max(ports))]
              for x in rows]
    return [z for z in product(*eligible) if mode=='F' or len(set(z))==len(z)]


def analysis():
    out={}
    for b in draw.GROUPS:
        real=w.pairing(b)['raw']
        base=opt.plans(b)
        gaps={}
        naive={}
        for a in 'AB':
            x,y=('A','B') if a=='A' else ('B','A')
            gaps[a]=cheapest(real[a],base['F'][x]['forms'],base['F'][y]['forms'])
        for m in 'FC':
            candidates=totals(real['A'],m)
            require(all(candidates==totals(t,m) for t in real.values()),'label dependence')
            naive[m]=dict(assignments=candidates,
                          regret={a:[base[m][a]['top']-opt.cross(real[a],z) for z in candidates]
                                  for a in 'ABX'})
        out[str(b)]=dict(loss=gaps,totals=naive)
    return out


def report(data):
    out=['# 最少让出几件，动作就不再指向原来那一边','',
         '[先提出的问题](../../../fieldnotes/184-one-move.md) · [所有替代动作与合计法](slack.json) · [计算](slack.py) · [最优值](OPTIMUM.md)','',
         '仅用任务表推算。不限容量，在所有不再严格更近原侧最优形状的动作里找得分最高的，平局也算失去方向。表中“必须少收”是最优分减去这个最高分。“更好指派数”是比这个门槛得分还高的不同指派数，它们全都保证原方向。第 1 至 5 组原表相同，只换行列名与分配型号，合在一行。','',
         '| 组 | A 必须少收 | 更好指派数 | A 失去方向的例子 | B 必须少收 | 更好指派数 | B 失去方向的例子 |',
         '|---|---:|---:|---|---:|---:|---|']
    selected=('1','6','7','8','9','10')
    for k in selected:
        desc=[]
        for a in 'AB':
            s=data[k]['loss'][a]
            desc+=[str(s['loss']),str(s['better']),opt.label(s['form'])]
        title='1–5' if k=='1' else k
        out.append('| '+title+' | '+' | '.join(desc)+' |')
    out+=['','每行按自己的损失从小到大排列，从全零损失出发，每一步只把一行移到下一个选择。每种指派都有一条损失不降的可达路径。按总损失从小到大取出，遇到第一个非正方向就有上界。再依原列顺序穷举所有总损失严格较小的行动，逐件验证方向，排除更小解。','',
          '## 如果完全不看各个格子的件数','',
          '不限容量时，所有行都去总数最大的口。限量时，把行总数与它相同的列配起来，不可重用。总量有并列时枚举所有可能。以下列的是差最高分多少件，零表示不用读配对关系也存在满分做法。每列各值依同一个候选列表排列。','',
          '| 组 | 限制 | 可能指派 | A 差几件 | B 差几件 | 打乱后差几件 |',
          '|---|---|---:|---|---|---|']
    for k,z in data.items():
        for mode,t in z['totals'].items():
            values=' | '.join('、'.join(map(str,t['regret'][a])) for a in 'ABX')
            out.append(f"| {k} | {mode} | {len(t['assignments'])} | {values} |")
    out+=['','即便实交与某种只看总量的算法逐项相同，也不能判定来访者是否读过格子。若一套指派与上述算法不同，也不代表只有读完整张表才能做到。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=analysis()
    print({k:[z[k]['loss'][a]['loss'] for a in 'AB'] for k in z})
    opt.write_files({'slack.json':dump(z)+'\n','SLACK.md':report(z)},'--write' in sys.argv)
