"""Static illustrations from the public trajectories."""
from html import escape
from math import hypot
from csv import DictReader
from pathlib import Path
from ring import RINGS, EDGE, contact, costs, weather, track, miss, service, NAME

ROOT = Path(__file__).resolve().parent
INK, GRAY, RULE = '#132f40', '#435e6e', '#bdcbd3'
BLUE, GOLD = '#006e78', '#a14309'
SEA, SUN, CLOUD = '#dcf4f0', '#ffead5', '#f1f5f7'


class Panel:
    def __init__(self, width, height, title, desc):
        self.raw = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                    f'width="{width}" height="{height}" role="img">',
                    f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
                    '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
                    'text-anchor="middle">']
        self.rect(0, 0, width, height, 'white', 0)

    def rect(self, x, y, w, h, color, r=9):
        self.raw.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def label(self, x, y, text, size=20, color=INK, weight=500, align='middle'):
        self.raw.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
                        f'font-weight="{weight}" fill="{color}">{escape(str(text))}</text>')

    def line(self, x1, y1, x2, y2, color=RULE, width=2):
        self.raw.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" '
                        f'stroke-width="{width}" stroke-linecap="round" fill="none"/>')

    def arrow(self, p, q, color):
        a, b = p
        c, d = q
        length = hypot(c-a, d-b)
        x, y = (c-a)/length, (d-b)/length
        u, v = c-28*x, d-28*y
        points = [(u,v), (u-17*x-10*y,v-17*y+10*x), (u-17*x+10*y,v-17*y-10*x)]
        pts = ' '.join(f'{j:.2f},{k:.2f}' for j,k in points)
        self.raw.append(f'<polygon fill="{color}" points="{pts}"/>')

    def svg(self):
        return '\n'.join(self.raw+['</g>', '</svg>', ''])


def drawing(t,c,h,highlight,color):
    top,bottom,mid = 165,405,285
    nodes = {'S':(c,top),'T':(c,bottom),'L':(c-112,mid),'R':(c+112,mid)}
    for i,(a,b) in enumerate(['SL','SR','LT','RT','LR','ST']):
        active = EDGE[i] in highlight
        assert h[i] or not active
        tint = color if active else GRAY if h[i] else RULE
        width = 8 if active else 4 if h[i] else 2
        if i==5:
            t.raw.append(f'<path d="M{c},{top} C{c+246},{top} {c+246},{bottom} {c},{bottom}" '
                         f'stroke="{tint}" stroke-width="{width}" fill="none"/>')
        else:
            t.line(*nodes[a],*nodes[b],tint,width)
    for i,(dx,y) in enumerate([(-56,225),(56,225),(-56,345),(56,345),(0,mid),(184,mid)]):
        active = EDGE[i] in highlight
        width = 70 if isinstance(h[i],str) else 52
        t.rect(c+dx-width//2,y-17,width,34,color if active else CLOUD,6)
        t.label(c+dx,y+7,EDGE[i]+' '+str(h[i]),19,'white' if active else INK if h[i] else GRAY,650)
    for label,(x,y) in nodes.items():
        t.rect(x-19,y-19,38,38,INK,19)
        t.label(x,y+7,label,20,'white',700)


def renewal():
    with (ROOT/'break2_0.tsv').open() as f:
        [event] = [e for e in DictReader(f,delimiter='\t')
                   if [int(e[k]) for k in ('q','ring','j','l','t','cut','phase')]==[4,16,-3,-3,3,0,0]]
    r = costs(-3,-3,3)
    advance = weather(2,4,contact(RINGS[16]))
    h = miss(tuple(map(int,event['before'])))
    tr = track(h,r,advance)
    assert [service(s) for s in tr.states[:3]]==['','','UDVW']
    assert ''.join(NAME[m] for m in tr.moves[:2])=='IR'
    assert advance((0,0,0,0,0,1),4)==tr.states[1]
    assert track(h,r,advance,flat=True).moves==[4,4]
    t = Panel(1200,643,'横管还干着，左右已经重新相通',
              '直槽 e 的余料开出 bd，乙第一次走 bd，余料又打开 a 和 c。只留 e 的一层也能重现。')
    t.label(35,46,'横管还干着，左右已经重新相通',32,INK,700,'start')
    t.label(1165,44,'环 16   /   早晨读数   /   0 表示干槽',20,GRAY,500,'end')
    t.line(35,68,1165,68)
    for x in [400,800]:
        t.line(x,94,x,490)
    for i,(head,route,detail) in enumerate([
            ('日 1   ·   乙只能走 e','e','直槽的余料分别流到 d 和 b'),
            ('日 2   ·   乙首次改走 bd','bd','d 把料送到 a，b 把料送到 c'),
            ('日 3   ·   左右从此相通','abcd','上路 ab 和下路 cd 同时恢复')]):
        m = 200+400*i
        tint = BLUE if i<2 else GOLD
        t.label(m,110,head,24,tint,700)
        drawing(t,m-34,tr.states[i],route,tint)
        t.label(m,464,detail,20,INK,550)
    t.rect(32,505,1136,108,CLOUD,12)
    t.label(52,545,'日 2 的选择',21,INK,700,'start')
    t.label(210,545,'照实读数，bd 要 8.7，e 要 9.5。把活槽都读作一层，e 只要 8.5，乙就一直走 e。',21,BLUE,600,'start')
    t.label(52,585,'反查旧料',21,INK,700,'start')
    t.label(210,585,'抹去日 1 的 b，只留 e 一层，次晨完全一样。让水改道的厚薄差是重新造出的。',21,GRAY,500,'start')
    return t.svg()


def groups(t,c,y,order,state,highlight,color):
    for n,m in enumerate(order):
        x = c+(n-2.5)*51
        amount = state[EDGE.index(m)]
        active = m in highlight
        t.label(x,y-19,m,20,color if active else GRAY,650)
        t.rect(x-22,y-7,44,46,color if active else CLOUD if not amount else '#dbe5eb',7)
        t.label(x,y+24,amount,24,'white' if active else INK if amount else GRAY,650)


def stock():
    from chain import CHAINS, drains
    from position import retain
    with (ROOT/'line4_1.tsv').open() as f:
        [e] = [z for z in DictReader(f,delimiter='\t') if
               [int(z[k]) for k in ('q','chain','j','l','t','cut','phase')]==[5,28,-5,-1,3,2,3]]
    h = miss(tuple(map(int,e['before'])))
    step = drains(4,5,CHAINS[28])
    order = ''.join(EDGE[i] for i in CHAINS[28])
    a,b = [track(s,costs(-5,-1,3),step) for s in [h,retain(h,4)]]
    assert a.moves[:2]==b.moves[:2]==[4,1]
    assert service(a.states[2])=='XDW' and not any(service(z) for z in b.states)
    assert service(step(b.states[2],1))=='XDW'
    t = Panel(1200,642,'头两天水走得一样，第三天只有一边恢复',
              '链 28 的等动作对照。原有 b 和 d 两边各留三层，过水后够分给外侧，清掉则不够。')
    t.label(36,48,'头两天水走得一样，第三天只有一边恢复',32,INK,700,'start')
    t.label(1164,46,'链 28   /   按收料口顺序排列',20,GRAY,500,'end')
    for i,(c,title) in enumerate(zip([304,648,992],['日 1   ·   先走 e','日 2   ·   都改走 bd','日 3   ·   查左右通断'])):
        t.label(c,121,title,23,INK,700)
        for j,(tr,caption) in enumerate([(a,['两侧各有 3 层','两侧都能分给邻口','横管 x 与下路 cd 都通了']),
                                        (b,['只给 e 留 3 层','两侧都不够分','仍断，往后乙一直走 e'])]):
            tint = BLUE if not j else GOLD
            y = 194+180*j
            groups(t,c,y,order,tr.states[i],('e','bd','cx' if not j else '')[i],tint)
            t.label(c,y+79,caption[i],19,tint,550)
    t.label(36,210,'原态',24,BLUE,700,'start')
    t.label(36,390,'删料',24,GOLD,700,'start')
    for y in [72,311,491]:
        t.line(36,y,1164,y)
    t.label(36,536,'日 2 的结算',22,INK,700,'start')
    t.label(213,536,'每段加 5、损 1、最多留 4。原态每侧多出 3 层，能分给两邻口。删料后只多 1 层。',21,INK,500,'start')
    t.label(36,589,'仍有别的办法',22,INK,700,'start')
    t.label(213,589,'删料后若让乙在日 3 再走一次 bd，日 4 就能接通。断口并没有失去所有恢复机会。',21,GRAY,500,'start')
    return t.svg()


def witness(t):
    from after import history
    with (ROOT/'wind2_1.tsv').open() as f:
        [event] = [e for e in DictReader(f,delimiter='\t')
                   if e['slow']=='b' and [int(e[k]) for k in
                       ('q','chain','wear','j','l','t')]==[5,2,1,3,1,t]
                   and e['before']=='353336']
    r,pre,before,actual = history(event)
    assert all(i in [0,2,4] for i in pre.moves+before.moves)
    assert actual.states[:2]==[(0,4,0,0,0,3),(0,3,0,3,0,6)]
    return event,r,actual


def recovered():
    e,r,path = witness(3)
    assert path.states[2]==(3,6,3,6,3,6) and e['plain_main']==e['strong']=='1'
    assert e['to']=='dca' and e['feasible']=='NFF'
    t = Panel(1200,684,'从来没走过的 b 留住了第一份机会',
              '失约后只剩 e 和 b。直槽 e 能开 d，b 的残料还在，乙第一次选择 bd。把 b 的料挪给 d 就永远不通。')
    t.label(35,47,'没走过水的 b，接住了邻槽溢出的料',32,INK,700,'start')
    t.label(1165,44,'链 2   /   接触顺序  a  b  c  x  d  e',20,GRAY,500,'end')
    t.line(35,70,1165,70)
    for x in [400,800]:
        t.line(x,94,x,503)
    titles = ['日 1   ·   左右已经断开','日 2   ·   第一次走 bd','日 3   ·   左右永久再通']
    notes = [('乙只能走 e，余料流到 d','b 上还有 4/3 层'),
             ('走 bd 花 9.1，走 e 花 9.5','b 与 d 恰好各有 1 层'),
             ('b 把料给 a、c，d 给 x、e','五条左右通路全部恢复')]
    for i,(head,active,tint) in enumerate(zip(titles,['b','bd','x'],[GOLD,BLUE,GOLD])):
        c = 200+400*i
        t.label(c,110,head,24,tint,700)
        z = [x//3 if x%3==0 else f'{x}/3' for x in path.states[i]]
        drawing(t,c-34,z,active,tint)
        t.label(c,461,notes[i][0],20,INK,600)
        t.label(c,491,notes[i][1],19,GRAY,500)
    t.rect(32,530,1136,125,CLOUD,12)
    t.label(55,576,'只挪位置',21,INK,700,'start')
    t.label(203,576,'把日 1 的 4/3 层从 b 挪给 d，乙仍只能走 e。以后只能润到 d，怎样选都不能接通。',21,GOLD,600,'start')
    t.label(55,623,'撤掉保护',21,INK,700,'start')
    t.label(203,623,'库存照旧，改回每晚都损失一层。日 2 的 b 还剩 1/3 层，足够让乙改走 bd。',21,BLUE,600,'start')
    return t.svg()


def window():
    from fractions import Fraction
    t = Panel(1200,535,'更厚会让新路变贵','乙选 bd 要求 b 有料而且不能太厚。直槽便宜一层后，普通风化留下的三分之一反而能让它改道。')
    t.label(35,48,'b 要有料，也不能贵到让乙绕开',32,INK,700,'start')
    t.label(1165,47,'日 2   /   d 有 1 层，e 有 2 层',20,GRAY,500,'end')
    t.line(35,71,1165,71)
    t.label(35,108,'横轴表示 b 剩下几层。走 bd 花 8.1 加上 b 的层数。青色线段内才会走 bd。',22,GRAY,500,'start')
    x0,scale = 366,449
    for i,k in enumerate((3,2)):
        event,r,path = witness(k)
        assert event['plain_main']=='1' and event['main']==str(1-i)
        base = Fraction(4)+Fraction(r[1],30)+1
        direct = Fraction(6)+Fraction(r[4],30)
        cap = direct-base
        assert (Fraction(1,3)<cap) and (cap>1)==(not i)
        y = 215+145*i
        c = x0+int(cap*scale)
        t.label(36,y-15,f'直槽 e 花 {float(direct):.1f}',24,INK,650,'start')
        t.label(36,y+23,'两种风化都能救回' if not i else '仅改回普通风化能救回',20,BLUE if not i else GOLD,600,'start')
        t.line(x0,y,1115,y,RULE,5)
        t.rect(x0,y-6,c-x0,12,BLUE,6)
        for x,amount in [(x0,'0'),(c,f'{float(cap):.1f}')]:
            t.rect(x-9,y-9,18,18,BLUE,9)
            t.rect(x-5,y-5,10,10,'white',5)
            t.label(x,y+42,amount,20,GRAY,550)
        for level,label in [(Fraction(1,3),'普通  1/3'),(1,'慢  1')]:
            x = x0+int(scale*level)
            col = BLUE if level<cap else GOLD
            t.rect(x-9,y-9,18,18,col,9)
            t.line(x,y-13,x,y-30,col,2)
            t.label(x,y-44,label,20,col,650)
    t.rect(33,430,1134,75,CLOUD,10)
    t.label(54,475,'直槽便宜时，1/3 层让 bd 只花约 8.43，刚好胜过 8.5。留着整整一层，乙就一直走 e。',22,INK,550,'start')
    return t.svg()


def surplus():
    from after import history
    from ring import variable
    cases = []
    for i,q in enumerate([4,5]):
        with (ROOT/f'wind2_{i}.tsv').open() as f:
            [e] = [e for e in DictReader(f,delimiter='\t') if e['slow']=='b' and
                   [int(e[k]) for k in ('q','chain','wear','j','l','t','cut','phase')]==
                   [q,2,1,3,1,2,0,1]]
        cases.append(history(e))
    assert cases[0][:3]==cases[1][:3]
    assert cases[0][3].states[:2]==cases[1][3].states[:2]
    t = Panel(1200,583,'多添一层，反而失去改道机会',
              '相同的完整前史，添四层在第 4 天改道，添五层让 d 的余料变厚，乙就没有改道。')
    t.label(35,48,'多添一层，反而失去改道机会',32,INK,700,'start')
    t.label(1165,46,'同一链、同一阻力、同一整段前史',20,GRAY,500,'end')
    t.line(35,70,1165,70)
    t.label(35,111,'从日 2 起走 e 一直花 8.50。走 bd 必须比它更便宜，乙才会改道。',22,INK,550,'start')
    xs = [300,610,920]
    def y(v):
        return round(386-114*(v-8.5),1)
    for x,day in zip(xs,[2,3,4]):
        t.label(x,167,f'日 {day}',21,GRAY,600)
        t.line(x,188,x,431,CLOUD,3)
    t.line(167,y(8.5),1122,y(8.5),GRAY,2)
    t.label(143,y(8.5)+6,'e   8.50',21,GRAY,600,'end')
    for no,(r,pre,normal,tr) in enumerate(cases):
        vals = [(variable(s)[1]+r[1])/30+4 for s in tr.states[1:4]]
        color = GOLD if no else BLUE
        assert tr.moves[3]==(4 if no else 1)
        for j,(x,fee) in enumerate(zip(xs,vals)):
            z = y(fee)
            if j:
                t.line(xs[j-1],y(vals[j-1]),x,z,color,4)
        for j,(x,fee) in enumerate(zip(xs,vals)):
            z = y(fee)
            if j==0 and not no:
                continue
            col = INK if j==0 else color
            t.rect(x-8,z-8,16,16,col,8)
            t.label(x,z-18 if j<2 or no else z+33,f'{fee:.2f}',21,col,650)
            if j==2:
                t.label(x+50,z+7 if no else z+33,'添 5 层' if no else '添 4 层',21,col,650,'start')
    t.label(140,275,'走 bd 的费用',19,GRAY,500,'end')
    t.rect(33,460,1134,96,CLOUD,10)
    t.label(53,499,'添 4 层时，d 一直只有一层，b 越来越薄。日 4 乙改走 bd，日 5 起左右永久相通。',21,BLUE,600,'start')
    t.label(53,535,'添 5 层时，日 3 起 d 有两层。乙一直走 e，等到 b 干了，左右再也没通。',21,GOLD,600,'start')
    return t.svg()


def figures():
    return {'ring.svg':renewal(),'chain.svg':stock(),'trace.svg':recovered(),'price.svg':window(),
            'dose.svg':surplus()}
