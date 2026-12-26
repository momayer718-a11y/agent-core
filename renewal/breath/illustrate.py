"""Render measured grids and check every square and marker against the public ledger."""
from html import escape
from xml.etree import ElementTree as ET

from . import pages, metrics as m, cut, verify
from .surface import require

INK, MUTED, BG, LINE = '#153941','#48656c','#f8f8f3','#cbd9d6'
L, R, NEUTRAL = '#14766c','#cd591c','#dfe6e4'
LPALE, RPALE = '#b0d7cc','#f0c5a2'


class Chart:
    def __init__(self,width,height,title,desc):
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                    f'viewBox="0 0 {width} {height}" role="img">',
                    f'<title>{escape(title)}</title>',f'<desc>{escape(desc)}</desc>',
                    f'<rect width="{width}" height="{height}" fill="{BG}"/>',
                    '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
        self.expected = {}

    def text(self,x,y,s,size=17,w=400,fill=INK,anchor='start'):
        self.out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" '
                        f'fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def path(self,commands,color=LINE):
        self.out.append(f'<path d="{commands}" stroke="{color}" fill="none"/>')

    def square(self,x,y,size,fill):
        self.out.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" '
                        f'rx="{min(2,size/7):.2f}" fill="{fill}"/>')

    def grid(self,name,x,y,step,colors,marks=()):
        self.out.append(f'<g id="{name}">')
        edge = step-1 if step<12 else step-2
        for k,c in enumerate(colors):
            xx,yy = x+step*(k%10),y+step*(k//10)
            self.square(xx,yy,edge,c)
            if k in marks:
                self.out.append(f'<circle cx="{xx+edge/2}" cy="{yy+edge/2}" r="{edge*.19:.1f}" fill="white"/>')
        self.out.append('</g>')
        require(name not in self.expected and len(colors) in (100,140),'grid')
        self.expected[name] = x,y,step,edge,colors,marks

    def finish(self):
        svg = '\n'.join(self.out+['</g></svg>'])+'\n'
        root = ET.fromstring(svg)
        all_ids = [t for t in root.iter() if t.get('id')]
        require(len(self.expected)==len(all_ids),'grid count')
        for node in all_ids:
            x,y,step,edge,colors,marks = self.expected[node.get('id')]
            rects = [t for t in node if t.tag.endswith('rect')]
            dots = [t for t in node if t.tag.endswith('circle')]
            require([q.get('fill') for q in rects]==colors and all(
                float(q.get('x'))==x+step*(i%10) and float(q.get('y'))==y+step*(i//10)
                for i,q in enumerate(rects)),'incorrect rectangle')
            require([(float(q.get('cx')),float(q.get('cy'))) for q in dots]==
                    [(x+step*(i%10)+edge/2,y+step*(i//10)+edge/2) for i in sorted(marks)],'marker')
        return svg


def transfer_figure(h):
    r = verify.audit(h,strict=False)
    base = verify.spec()
    d = Chart(1232,672,'第 8 块地 · 差异在十行里换了位置',
              '四次交接的实际内圈开关。深色表示在这一场雨中，为原样生成下一对盘面必须保留的单侧开关。')
    d.text(36,47,'第 8 块地   /   哪些格子把差别传了下去？',30,650)
    d.text(36,82,'每幅只画实际留下的十行。两边都开或都没开用灰色，浅色差异可以抹掉，深色差异须保留。',17,400,MUTED)
    d.path('M36 106 H1196')
    for x,color,label in [(746,L,'仅 A 开过'),(880,R,'仅 B 开过')]:
        d.square(x,30,17,color)
        d.text(x+26,45,label,16)
    d.out.append(f'<circle cx="1020" cy="39" r="7" fill="{INK}"/>')
    d.out.append('<circle cx="1020" cy="39" r="3" fill="white"/>')
    d.text(1035,45,'深色中两边都空',16)
    for j,title in enumerate(('首次扩大后','缩回第一代后','缩回第二代后','缩回第三代后'),1):
        x = 55+(j-1)*295
        center = x+119
        z = cut.link(r,8,j,base)
        point = z['minimal']
        keep = set(point['keep_for_A']+point['keep_for_B'])
        dry = set(z['both_dry_differences'])
        a,b = [m.mask(v)&m.SMALL for v in m.early(r,8,j)]
        colors = [NEUTRAL if i not in a^b else
                  ((L if i in a else R) if i in keep else (LPALE if i in a else RPALE))
                  for i in range(100)]
        require({i for i,c in enumerate(colors) if c in (L,R)}==keep,'highlight')
        d.text(center,146,title,20,600,INK,'middle')
        d.grid(f'stage-{j}',x,170,24,colors,keep&dry)
        d.text(center,447,f'共差 {len(a^b)} 格，须保留 {len(keep)} 格',19,650,INK,'middle')
        d.text(center,478,f'其中 {len(keep&dry)} 格两边当时都没果',16,400,MUTED,'middle')
        d.text(center,521,f'下一对盘面换果 {len(point["only_A_fruit"])} 颗',18,600,L,'middle')
        if j<4:
            d.path(f'M{center+147} 131 v396')
    d.path('M36 552 H1196')
    d.text(36,590,'第一步只需保留第 97 格。下一步必须保留的是 47、49、54、57、90，第 97 格已经可以抹掉。',19,600)
    d.text(36,624,'左上为 0，向右逐格编号。保持雨序和两边共同开关不变，只许清除单侧开关。最后一次扩张用全新外圈。',16,400,MUTED)
    d.text(36,650,'图中追踪的是开关对下一张盘面的作用。它不能证明某个旧开关决定了下一位访客的选择。',16,400,MUTED)
    for stage_index,expected in [(1,[97]),(2,[47,49,54,57,90])]:
        witness = cut.link(r,8,stage_index,base)['minimal']
        require(sorted(witness['keep_for_A']+witness['keep_for_B'])==expected,'required positions')
    require(cut.link(r,8,1,base)['minimal']['clear_to_merge']==[97]
            and cut.link(r,8,2,base)['minimal']['clear_to_merge']==[47,49,54,57,90],'annotation')
    return d.finish()


def trajectory_figure(h):
    r = verify.audit(h)
    d = Chart(1260,1266,'八块地的两条历史',
              '绿和橙分别为仅 A 或仅 B 一侧开过的格，灰为两侧相同。第五列外圈从空白重建。')
    d.text(40,48,'扩大，缩回，再扩大   /   逐格比较两条历史',30,650)
    d.text(40,85,'起点只在最后两行不同，B 多开 20 格。这里展示后来者实际选中的差异，缩小时不画外圈。',17,400,MUTED)
    for x,color,label in [(778,L,'只有 A 开'),(928,R,'只有 B 开'),(1078,NEUTRAL,'两侧相同')]:
        d.square(x,30,17,color)
        d.text(x+25,45,label,16)
    d.path('M40 109 H1220')
    d.text(40,149,'地块',17,600)
    for j,name in enumerate(('初次扩大','缩回一代','缩回二代','缩回三代','再扩大 · 新外圈')):
        d.text(190+j*226,149,name,19,600,INK,'middle')
    for b in range(1,9):
        y=178+126*(b-1)
        d.path(f'M40 {y-12} H1220')
        d.text(40,y+55,f'{b:02}',23,640,MUTED)
        for j in range(1,6):
            x=107+226*(j-1)
            a,z = (r[b,j,tag] for tag in (('A0','B0') if j==5 else 'AB'))
            p,q = m.mask(a),m.mask(z)
            n = 10*a['view']['height']
            colors = [NEUTRAL if i not in p^q else L if i in p else R for i in range(n)]
            require({i for i,c in enumerate(colors) if c==L}==p-q and
                    {i for i,c in enumerate(colors) if c==R}==q-p,'shape')
            d.grid(f'earth-{b}-{j}',x,y,7,colors)
            d.text(x+83,y+24,f'差 {len(p^q)} 格',17,600)
            d.text(x+83,y+50,f'换果 {len(m.fruit(a)-m.fruit(z))} 颗',15,400,MUTED)
            if n==140:
                s=m.score(q)-m.score(p)
                d.text(x+83,y+76,f'方向 {s:+}',16,600,R if s>0 else L if s<0 else MUTED)
            else:
                d.text(x+83,y+76,'同盘合并' if a is z else '十行',15,400,MUTED)
    d.path('M40 1174 H1220')
    d.text(40,1212,'方向为最后两行开格数减去上面两行开格数，再取 B 侧减 A 侧。旧式为 +20。同方向不代表同一张图。',17,500)
    d.text(40,1243,'换果按一边独有的颗数计算。再扩大时使用 A0、B0 两条主线。所有小盘算式的离线外推都不进入此图。',16,400,MUTED)
    return d.finish()


def relation_figure(h):
    r = verify.audit(h,strict=False)
    pairs = (m.early(r,5,1),(r[5,5,'AB'],r[5,5,'BA']))
    d = Chart(1120,586,'第 5 块调换组 · 共同开格改变，差图未变',
              '第一代共同采第 10 行，第五代共同采第 11 行。只有左侧开的第 12、13 行逐格相同。')
    d.text(38,49,'第 5 块地   /   各自的图变了，差别却没有变',29,650)
    d.text(38,84,'只画新增的四行。上排是第一批新人。下排是三代小盘后，把两份旧外圈对调的结果。',17,400,MUTED)
    d.path('M38 107 H1082')
    d.square(758,31,16,INK)
    d.text(783,45,'实际开格',16)
    d.square(897,31,16,L)
    d.text(922,45,'只有左侧开',16)
    for x,title in [(320,'A 侧'),(601,'B 侧'),(914,'两侧之差')]:
        d.text(x,144,title,19,650,INK,'middle')
    for j,pair in enumerate(pairs):
        y=174+j*164
        a,b = [m.mask(t)&m.OUTER for t in pair]
        require(a-b==m.T and not b-a and a&b==set(range(100+10*j,110+10*j)),'shifted common row')
        d.text(38,y+35,('首次扩大','再次扩大')[j],21,650)
        d.text(38,y+65,('A  /  B','AB  /  BA')[j],17,400,MUTED)
        for line in range(4):
            d.text(181,y+16+22*line,str(10+line),15,500,MUTED,'end')
        for k,(x,selection) in enumerate(((211,a),(492,b),(805,a-b))):
            color = L if k==2 else INK
            for n in range(40):
                d.square(x+22*(n%10),y+22*(n//10),20,color if n+100 in selection else NEUTRAL)
            if k<2:
                desc = f"外圈开 {len(selection)} 格，全盘 {pair[k]['answer']['n']} 分"
            else:
                desc = '仅 A 侧开第 12、13 行'
            d.text(x+109,y+114,desc,16,500,INK if k<2 else L,'middle')
        d.text(461,y+54,'−',24,500,MUTED,'middle')
        d.text(757,y+54,'=',23,500,MUTED,'middle')
    d.path('M38 486 H1082')
    d.text(38,526,'共同开的行从 10 移到 11。两侧相减，40 个位置的状态全部重合，其中 20 格只在左边打开。',18,600)
    d.text(38,560,'这是交换旧外圈后的一对。第一批新人与起始程序的方向相反。差图相同不代表整盘、双图或原程序重现。',16,400,MUTED)
    return d.finish()


def exchange_figure(h):
    r = verify.audit(h,strict=False)
    d = Chart(1200,700,'第 3 块地 · 改变内圈与外圈',
              '每格代表一个真实外圈位置，圆点是果子，青色是实际开格。每个访客都拿到 18 分。')
    d.text(38,48,'第 3 块地   /   把两份旧外圈互换，会发生什么？',29,650)
    d.text(38,83,'每幅图只画再次扩大后的四行，位置依次为 100 至 139。六位不同访客都采中全盘的 18 颗。',17,400,MUTED)
    d.square(887,31,17,L)
    d.text(913,46,'实际开格',16)
    d.out.append(f'<circle cx="1038" cy="39" r="8" fill="{R}"/>')
    d.text(1056,46,'当场有果',16)
    d.path('M38 109 H1162')
    markers={}
    for col,title in enumerate(('外圈全新','接回旧 A 外圈','接回旧 B 外圈')):
        x=175+332*col
        d.text(x+144,150,title,21,650,INK,'middle')
        for j,inner in enumerate('AB'):
            tag=inner+'0AB'[col]
            v=r[3,5,tag]
            y=187+204*j
            fruit=m.fruit(v)&m.OUTER
            action=m.mask(v)&m.OUTER
            require(v['answer']['n']==18 and fruit<=action,'presented scores')
            if col:
                require((fruit,action)==((set(),set()) if col==1 else
                        ({120,129,132,136},m.T)),'physical swap')
            if not col:
                d.text(38,y+47,inner+' 内圈',21,650)
                d.text(38,y+76,'第三代小盘',16,400,MUTED)
            for i in range(4):
                d.text(x-12,y+20+i*29,10+i,14,500,MUTED,'end')
            for p in range(100,140):
                px,py=x+29*(p%10), y+29*(p//10-10)
                d.square(px,py,27,L if p in action else NEUTRAL)
                if p in fruit:
                    attr=f'{tag}-{p}'
                    markers[attr]=(px+13.5,py+13.5)
                    d.out.append(f'<circle data-cell="{attr}" cx="{px+13.5}" cy="{py+13.5}" '
                                 f'r="6.7" fill="#ed8131" stroke="white" stroke-width="2"/>')
            d.text(x+144,y+149,f'{tag}    {len(fruit)} 颗果，开 {len(action)} 格',18,550,INK,'middle')
    d.path('M38 580 H1162')
    d.text(38,620,'看右边两列。换内圈，结果没变。换旧外圈，4 颗果子出现，两位来访者都把它们扩成 20 个开格。',18,600)
    d.text(38,662,'左列没有恢复旧外圈。两位新人看到相同的 8 颗外圈果，却在 13 格上有不同选择。内圈果子并不相同。',16,400,MUTED)
    a,z=(r[3,5,t] for t in ('A0','B0'))
    require(m.fruit(a)&m.OUTER==m.fruit(z)&m.OUTER and len(m.fruit(a)&m.OUTER)==8 and
            len((m.mask(a)^m.mask(z))&m.OUTER)==13 and m.fruit(a)!=m.fruit(z),'fresh opening')
    svg=d.finish()
    doc=ET.fromstring(svg)
    require({t.get('data-cell'):(float(t.get('cx')),float(t.get('cy'))) for t in doc.iter()
             if t.get('data-cell')}==markers and len(markers)==24,'markers')
    return svg
