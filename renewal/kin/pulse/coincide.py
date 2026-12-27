"""A real ten-visit distance matrix and one explicitly different optimal explanation."""
from collections import Counter
from itertools import combinations, product
import json
import sys
from . import catalog_check, draw, movement, optimum as opt, unbundled as anon
from .surface import require,dump
from .. import graphs as g
from ..plate import Plate, LINE, INK, TEAL, GRAY, ORANGE


def alternate():
    # This item was found after the observations. It was never sent to visitors.
    ref=json.loads((draw.HERE/'catalog.json').read_text())['directory'][38]
    key,t=draw.cases()[8]
    require(list(key)==ref['key'],'wrong alternative')
    solution=ref['moves']['06']
    out={}
    for side in ('left','right'):
        hist,moves=movement.trajectory(key[3],g.edges(t[side]))
        values=sorted(hist)
        grid=[[moves['06'][i,j] for j in values] for i in values]
        require([sum(r) for r in grid]==[hist[x] for x in values],'margins')
        best=opt.free(grid)
        require(list(map(list,best['forms']))==solution[side],'unexpected forms')
        winners={}
        for path in product(*[[j for j,x in enumerate(row) if x==max(row)] for row in grid]):
            form=opt.form(path,len(values))
            require(opt.cross(grid,path)==best['top'],'non-optimal')
            winners.setdefault(form,path)
        out[side]=dict(table=grid,points=best['top'],winners=winners,values=values)
    return out


def example():
    facts=draw.shuffle('unbundled-v1:AB',
                       [(a,b,catalog_check.read_pick(b,a)) for b in range(1,6) for a in 'AB'])
    original=''.join('0' if a=='A' else '1' for a,_,_ in facts)
    d=anon.metric([p for _,_,p in facts])
    observation=json.loads((draw.HERE/'unbundled.json').read_text())['AB']
    require(list(map(list,d))==observation['whole']['matrix'] and original==observation['truth'],
            'different distances')
    dec=anon.raw(d)
    require(dec['free']['winners']==dec['equal']['winners']==[original],'not unique')
    table=alternate()
    # A concrete, selected witness. 1-5 use left, 6-10 use right.
    order=[0,0,1,1,1,2,0,0,0,2]
    shapes=[(3,2,2,2,2,1,1,1,1),(3,2,2,2,1,1,1,1,1,1),(3,2,2,1,1,1,1,1,1,1,1)]
    shapes=[q+(0,)*(15-len(q)) for q in shapes]
    labels='0000011111'
    rows=[]
    for i,(a,b,p) in enumerate(facts):
        q=shapes[order[i]]
        trial=table['left' if i<5 else 'right']
        path=trial['winners'][q]
        require(sum(row[j] for row,j in zip(trial['table'],path,strict=True))==trial['points']
                and opt.form(path,15)==q,'path conflict')
        rows.append(dict(i=i+1,id=f'{b:02}-F{a}',first=p,original=a,category=order[i],
                         substitute=q,side='L' if i<5 else 'R',points=trial['points'],
                         path=''.join(draw.NAMES[j] for j in path)))
    other=anon.metric([item['substitute'] for item in rows])
    require(d==other and len(d)==10,'distance mismatch')
    for i,j in combinations(range(10),2):
        # Compare using overlap counts, providing an independent check.
        for k in ('first','substitute'):
            a,b=rows[i][k],rows[j][k]
            require(sum(a)-sum(map(min,a,b))==d[i][j],'distance conflict')
    variants=[labels,''.join('1' if c=='0' else '0' for c in labels)]
    errors=[[i+1 for i in range(len(s)) if s[i]!=original[i]] for s in variants]
    mismatches=[(i+1,j+1) for i,j in combinations(range(10),2)
                if (original[i]==original[j])!=(labels[i]==labels[j])]
    require(errors==[[3,4,5,7,8,9],[1,2,6,10]] and len(mismatches)==24,'relabeling')
    loss=sum(d[i][j] for i,j in combinations(range(10),2) if labels[i]==labels[j])
    return dict(actual=original,hypothetical=labels,witness=rows,errors=errors,changed=mismatches,
                gap=loss,metric=d,grids={k:{key:val for key,val in v.items() if key!='winners'}
                                         for k,v in table.items()})

def picture(data):
    grid=data['metric']
    rows=data['witness']
    boxes=[[v['i'] for v in rows if v['category']==c] for c in range(3)]
    require(boxes==[[1,2,7,8,9],[3,4,5],[6,10]],'unexpected classes')
    require(all(grid[i['i']-1][j['i']-1]==abs(i['category']-j['category'])
                for i in rows for j in rows),'geometry')
    p=Plate(1240,776,'距离完全一样，谁和谁同家却能改变',
            '十件行动，三类各五、三、两件。实际与反事实所有距离相同，但四份归属改变。')
    p.text(44,58,'同一张距离表，两段不同的过去',36,700)
    p.text(1198,50,'10 份动作    /    45 对距离',19,600,GRAY,'end')
    p.text(44,100,'每个编号是一份行动。同列之间的距离是 0，相邻列之间是 1，最左和最右之间是 2。',21,400,GRAY)
    xvals=(388,720,1052)
    for pos,count in enumerate(boxes):
        x=xvals[pos]
        p.box(x-145,150,290,394,'white',14,LINE)
        p.text(x,194,'同形的 '+str(len(count))+' 份',21,600,INK,'middle')
        p.line(x-124,215,x+124,215,LINE)
        p.line(x-124,352,x+124,352,LINE)
    for j,yr in enumerate((282,430)):
        p.text(44,yr-3,['实际发生','另一种解释'][j],26,700)
        p.text(44,yr+32,['7 类货物','15 类货物'][j],21,450,GRAY)
        for u,group in enumerate(boxes):
            for r,i in enumerate(group):
                x=xvals[u]+(r-(len(group)-1)/2)*53
                left=rows[i-1]['original']=='A' if j==0 else rows[i-1]['side']=='R'
                if left:
                    p.dot(x,yr,22,TEAL)
                else:
                    p.box(x-21,yr-21,42,42,ORANGE,5)
                p.text(x,yr+7,i,19,650,'white','middle')
                if j and i in data['errors'][1]:
                    p.line(x-10,yr+37,x+10,yr+37,INK,4)
    p.dot(57,591,11,TEAL)
    p.text(81,598,'一边',19,550)
    p.box(182,580,22,22,ORANGE,4)
    p.text(219,598,'另一边',19,550)
    p.line(346,592,366,592,INK,4)
    p.text(382,598,'两边整体对调到最接近后，仍然换了归属',19,500,GRAY)
    p.box(42,633,1156,109,'#e1eeea',12)
    p.text(65,679,'45 对距离全部相同，24 对的同源判断却反过来。',26,700,TEAL)
    p.text(65,715,'每份行动在各自任务里都拿到最高分。下排是逐项算出的反例，没有新增访客。',19,450,INK)
    return p.finish()


def describe(data):
    out=['# 让 24 对同源判断翻转，45 个距离一个都不用改','',
         '[提出这个问题](../../../fieldnotes/197-families.md) · [原先的距离表](UNBUNDLED.md) · [全部替代任务和最优证据](coincide.json) · [生成并验证](coincide.py)','',
         '![十份行动分成五、三、二份，同一组距离有两段过去](coincide.svg)','',
         '## 两段历史逐件对照','',
         '前五次重复使用第 21 项。每人收到 7 类货的表，来自交换 2、5。下表按去名后混排的先后编号。第二段从第 39 项取材，和第 8 组用具及需求图相同，交换改为 0、6，得到 15 类货的两张表。它是从结果中找出的反例，不是新的实际访问。各自都限制两边各 5 份。','',
         '第一段的链接指向实际动作。第二段的货口按 ABCDEFGHJKLMNPQ 排列，跳过 I 和 O，按表的行序逐行写出指派。每人的实收等于各行最高数之和，已达到各自上限。反事实只需给出一种可以达到的动作，不要求新来者会主动选这一种。','',
         '| 号 | 实际访问 | 实交形状 | 另一段的来源 | 可行指派 | 实收和上限 | 另一段的形状 |',
         '|---:|---|---|---|---|---:|---|']
    require(draw.NAMES[:15]=='ABCDEFGHJKLMNPQ','port names')
    for r in data['witness']:
        key=r['id']
        out.append(f"| {r['i']} | [{key}](live/{key}.md) | {opt.label(r['first'])} | {r['side']} | "
                   f"`{r['path']}` | {r['points']:,} | {opt.label(r['substitute'])} |")
    out+=['','## 对读者完全一样','',
          '两段里，1、2、7、8、9 同形，3、4、5 同形，6 和 10 同形。三个类别按这个顺序，两两距离分别是 1、2、1。把十个编号每两件拿出来，逐一比对，45 个距离完全相同。这是交给读者的全部资料。','',
          '实际两边为 A 的 1、2、7、8、9 和 B 的 3、4、5、6、10。反例中 L 是前五个，R 是后五个。把 A 对 L 会错六份，把 A 对 R 会错四份。图里用第二种，错的分别为 1、2、6、10。只想问哪两个人来自同一边时，这四个与另外六个人之间的 4 × 6 = 24 对全部翻转。','',
          f"原来的组内距离和是 6，反例中两家的组内距离和为 {data['gap']}。同一个偏好组内接近的读者会在两种历史里都交出原来的分法。在第一段全对，在第二段至少错四份。即便换一个只凭这 45 个数的算法，也不可能保证两个世界都答对。给出相同输入时，它没有依据判断自己进了哪一个。",'',
          '## 解释的适用范围','',
          '这说明这些距离足够让某种分组重新出现，却还不足以独立指认历史。反例改了用具、需求图、交换和类别数。如果把原来的类别数、每个动作的形状或交换规则交回去，这一对反例就能被区分。没有证明任何关系都丢失来源，也没有从两种可能的存在推断它们同样常见。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=example()
    opt.write_files({'COINCIDE.md':describe(z),'coincide.json':dump(z)+'\n',
                     'coincide.svg':picture(z)},'--write' in sys.argv)
    print('checked two sets of 10 optimal actions, 45 unchanged distances, 24 changed pair labels')
