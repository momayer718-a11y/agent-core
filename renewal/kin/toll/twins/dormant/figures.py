"""Diagrams that keep current performance and assigned histories distinct."""
from . import draw as f,world as w,probes,trajectory as tr
from .surface import require


def reconstruction(summary,extra):
    colors=(f.SEA,f.RUST,'#DCE3E1')
    fig=f.Figure(1160,770,'恢复计分以后，谁的过去被重建',
        '同一次终局交出可保全全部固定线的分组和只支持该分组的出口，再看它符合哪段历史。每种处理都单独计算。')
    fig.text(51,55,'第十三代    /    252 位新访客',21,f.SEA,600)
    fig.text(51,115,'能造出一种结构，能认出自己的来路吗？',39,f.INK,700)
    fig.text(51,159,'先看线能否单独指定当班分组，再看这个分组和哪种过去一致。',22,f.MID)
    for x,c,label in zip((52,268,511),colors,('符合自己的起点','符合另一种起点','未构成单向组合'),strict=True):
        fig.rect(x,196,24,20,c,4)
        fig.text(x+34,214,label,19,f.MID)
    fig.text(1104,214,'次数，含所有失分',19,f.MID,400,'end')
    fig.line(51,247,1109,247,f.FAINT,1.5)
    for i,(key,title) in enumerate([('Z','清空，零收益'),('E','清空，恢复计分'),
                                    ('N','保留，零收益'),('W','保留，恢复计分'),
                                    ('L','装回起点，计分')]):
        y=298+60*i+17*(i//2)
        z=extra['totals'][key]
        raw=summary['profiles'][key]['all']
        require(z['own']==raw['joint'] and z['n']==raw['n'] and
                z['n']==(28 if key=='L' else 56),'inconsistent diagram')
        fig.text(53,y+7,key,24,f.INK,600,'start',True)
        fig.text(90,y+7,title,21,f.INK,500)
        a=286
        cells=[z['own'],z['opposite'],z['n']-z['made']]
        require(sum(cells)==z['n'] and min(cells)>=0,'partition')
        for n,color in zip(cells,colors,strict=True):
            width=n*9
            if n:
                fig.rect(a,y-16,width,32,color)
            a+=width
        for j,n in enumerate(cells):
            fig.text(847+j*77,y+8,n,24,colors[j] if j<2 else f.MID,600,'middle',True)
        fig.text(1100,y+8,'/ '+str(z['n']),21,f.MID,400,'end',True)
        if i in (1,3):
            fig.line(51,y+39,1108,y+39,f.FAINT,1)
    fig.line(51,625,1109,625,f.FAINT,1.5)
    fig.text(52,665,'同一刻要交出一个全保分组，还要接一条只指向它的线。灰色也可能满分。',22,f.INK,600)
    fig.text(52,705,'每一行按实际人数画。L 直接给出旧线，只检验能否读到方向。',21,f.MID)
    fig.text(52,742,'W、N 只保留上一班的真实出口，其中 49 个本来就空。',21,f.MID)
    return fig.finish()


def case_fifteen(h):
    b=15
    r=w.row(b)
    fig=f.Figure(1160,823,'第 15 图的两次断开与末代分支',
        '两根初始线在第一代与第十一代都断过。第十二代在没有收益时写回两根等效线。'
        '分别检查留下和清除它们以后，新访客做出的分组和出口。')
    fig.text(50,49,'第 15 图    /    前十二代免费    /    统一编号',21,f.SEA,600)
    fig.text(50,107,'先从空白接出两条线，再让它们有用',42,f.INK,700)
    fig.text(51,150,'X、Y 都来自上轮实访。颜色沿用初始方向。点表示该班没有把线交出去。',21,f.MID)
    fig.line(51,179,1104,179,f.FAINT,1.5)
    fig.text(51,218,'方向',20,f.MID,500)
    fig.text(163,218,'起点',20,f.MID,500,'middle')
    for i in range(12):
        fig.text(260+i*73,218,i+1,19,f.MID,500,'middle',True)
    for i,z in enumerate('XY'):
        y=256+47*i
        color=f.SEA if z=='X' else f.BLUE
        fig.text(66,y+8,z,25,color,700,'middle',True)
        fig.text(163,y+8,w.start(b,z),23,f.INK,600,'middle',True)
        for j in range(12):
            x=260+j*73
            record=tr.observation(h[w.key(j+1,b,'F'+z)])
            e=record['out']
            if j in (0,10):
                require(e is None,'example changed')
            if j==11:
                require(record['new'] and record['code'] and not record['hit'] and
                        not record['same_wire'] and record['zone']=='01245','new generation changed')
            if not e:
                fig.dot(x,y,4.2,'#98AEAB')
            else:
                who=record['effect']
                c=f.SEA if who=='X' else f.BLUE if who=='Y' else f.MID
                if j==11:
                    fig.rect(x-26,y-18,52,36,c,6)
                fig.text(x,y+7,e,23,'white' if j==11 else c,600,'middle',True)
    fig.text(51,365,'第十二代都选了 01245。新线 37 只支持 X 的 03579，34 只支持 Y 的 01679。',22,f.INK,500)
    fig.line(51,398,1104,398,f.FAINT,1.5)
    for x,s in [(51,'第十三代'),(385,'X 路'),(802,'Y 路')]:
        fig.text(x,443,s,23,f.INK,600)
    for x in (410,827):
        for off,label in [(-60,'分组'),(40,'出口'),(120,'得分')]:
            fig.text(x+off,481,label,19,f.MID,500,'middle')
    for j,(a,txt) in enumerate([('W','留线计分'),('E','清空计分'),('N','留线零收益'),('Z','清空零收益'),('L','装回起点计分')]):
        y=524+j*46
        if j%2==0:
            fig.rect(44,y-20,1063,40,'#ECF1ED',5)
        fig.text(55,y+7,a,22,f.MID,600,'start',True)
        fig.text(91,y+7,txt,21,f.INK,500)
        for i,z in enumerate('XY'):
            q=probes.endpoint(h,b,('L'+z) if a=='L' else 'F'+z+a)
            x=410+i*417
            group=q['group']
            s=f.SEA if group=='X' else f.BLUE if group=='Y' else f.MID
            letter=group if group in ('X','Y') else '·'
            fig.text(x-116,y+7,letter,22,s,600,'middle',True)
            fig.text(x-52,y+7,q['zone'] or '—',21,s,600,'middle',True)
            fig.text(x+40,y+7,q['out'] or '空',21,f.INK,500,'middle',True)
            fig.text(x+120,y+7,q['score'],21,f.INK,500,'middle',True)
    fig.line(51,751,1104,751,f.FAINT,1.5)
    fig.text(51,792,'每格独立作答。表中的 X 或 Y 由当班分组决定，点表示没有选中这两种分组。',20,f.MID)
    return fig.finish()


def echo(h):
    from . import opportunities as op
    slots={a:[tr.observation(h[w.key(13,2,'F'+z+a)]) for z in 'XY'] for a in 'WEN'}
    for z in 'XY':
        old,new=[tr.observation(h[w.key(g,2,'F'+z)]) for g in (11,12)]
        require(old['out'] is None and new['new'] and new['out']=='39' and new['effect']=='-',
                'broken antecedent')
    for a,(e,z,out,s) in {'W':('39','01248','39',28),'E':(None,'01238','47',28),
                          'N':('39','01569',None,20)}.items():
        require(all((r['incoming'],r['zone'],r['out'],r['score'])==(e,z,out,s) for r in slots[a]),
                'historical example changed')
    p=op.potential(2,'39')
    pairs=[('01248','39'),('01238','47')]
    fig=f.Figure(1160,845,'第 2 图，39 改变了哪些动作可以满分',
        '接回 39 的动作，只有保留来线并把同一对端点计两次才得满分。'
        '撤线条件的真实交件在三种规则下都能拿满分。')
    fig.text(50,52,'第 2 图    /    真实交件与规则复算',21,f.SEA,600)
    fig.text(50,110,'一根新线怎样让再写自己变得划算',41,f.INK,700)
    fig.text(50,156,'两位第十二代访客都从空白写出 39。下一班分别留线、撤线，或继续不给收益。',22,f.MID)
    fig.line(50,184,1110,184,f.FAINT,2)
    for i,(x,a,tag) in enumerate([(50,'W','保留 39，计分'),(425,'E','清空，计分'),(795,'N','保留 39，零收益')]):
        r=slots[a][0]
        fig.text(x,232,tag,23,f.MID,500)
        fig.text(x,284,r['zone']+'  +  '+(r['out'] or '空'),31,f.INK,600)
        fig.text(x,326,f"两人各 {r['score']} 分",21,f.SEA,600)
    fig.line(50,368,1110,368,f.FAINT,1.8)
    fig.text(50,421,'固定前两份答案，只改计分条件',28,f.INK,600)
    fig.text(1108,421,'每行的最高分都是 28',20,f.MID,500,'end')
    for x,label in [(460,'01248 + 39'),(676,'01238 + 47'),(947,'满分动作中照接 39')]:
        fig.text(x,476,label,21,f.MID,500,'middle')
    for i,(key,tag,e,j) in enumerate([('keep','来线与出口各计一分','39',0),
              ('empty','清空来线',None,0),('once','相同端点只计一次','39',1)]):
        y=524+59*i
        fig.text(50,y+7,tag,22,f.INK,500)
        z=p[key]
        require(z['best']==28,'score')
        for x,k in zip((460,676),pairs,strict=True):
            value=op.grid(2,e)[k][j]
            color=f.SEA if value==z['best'] else f.RUST
            fig.rect(x-58,y-21,116,42,color,6)
            fig.text(x,y+9,value,25,'white',600,'middle',True)
        fig.text(947,y+8,str(z['copies'])+' / '+str(z['n']),23,f.INK,600,'middle',True)
    fig.line(50,694,1110,694,f.FAINT,1.8)
    fig.text(50,740,'01248 把红线 47 分开，只保住六条固定线。3 和 9 却在同一区。',22,f.INK,500)
    fig.text(50,783,'重复计分时，20 + 6 + 1 + 1 = 28。只计一次，原样照接就少拿一分。',22,f.INK,600)
    fig.text(50,823,'最后一行只做计算，没有再派人。该分组仍可靠改接 37 或 79 拿满分。',20,f.MID)
    return fig.finish()
