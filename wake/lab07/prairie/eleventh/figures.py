"""Static illustrations from the public trajectories."""
from html import escape
from math import hypot
from cargo import (read, Bed, Block, ORDER, LOSS, dawn, label, coating,
                   mixing, service, choose, PATH, NAMES, LINKS)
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


def heading(width,height,tag,title,note):
    p = Panel(width,height,title,note)
    p.rect(36,29,8,76,BLUE,3)
    p.label(62,48,tag,18,BLUE,650,'start')
    p.label(60,93,title,32,INK,700,'start')
    p.label(37,138,note,19,GRAY,450,'start')
    return p


def issue(p,x,y,t,color=INK):
    p.label(x,y,t,22,color,650,'start')


def read_one(name,**keys):
    return next(e for e in read(name+'.tsv') if all(e[k]==v for k,v in keys.items()))


def example(t):
    row = read_one('grid1', n='2660')
    block = Block(2660,int(row['H']),int(row['q']),ORDER.index(row['chain']),
                  LOSS.index(tuple(map(int,row['wear']))),row['m'],int(row['k']))
    bed = Bed(block)
    h = dawn(block)[1]
    v = bed.walk(h,t,('R',4))
    assert v.start==1 and v.moves=='RIIR'
    return bed,v


def box(p,x,y,w,h,color):
    p.rect(x-w/2,y-h/2,w,h,color,8)


def pipes(p,x,y,state,m,flow):
    points = dict(L=(x-103,y),S=(x,y-94),T=(x,y+94),R=(x+103,y))
    labels = [(x-71,y-64),(x+71,y-64),(x-71,y+64),(x+71,y+64),(x,y)]
    # Only the masks on this specific recorded path are drawn.
    assert label(tuple(v>0 for v in state)) in {'01011','11111','01111'}
    for i,(a,b) in enumerate(LINKS):
        u,v = points[a],points[b]
        if i in PATH[m]:
            p.line(*u,*v,'#f6b978',14)
        if not state[i]:
            p.raw.append(f'<path d="M{u[0]} {u[1]} L{v[0]} {v[1]}" stroke="{RULE}" '
                         'stroke-width="3" stroke-dasharray="5 5"/>')
        else:
            p.line(*u,*v,BLUE if flow.incoming[i] else GRAY,5)
            if flow.incoming[i]:
                if b=='R':
                    u,v = v,u
                p.arrow(u,v,BLUE)
    for i,xy in enumerate(labels):
        box(p,*xy,43,26,'white')
        p.label(xy[0],xy[1]+6,f'{NAMES[i]} {state[i]}',17,INK if state[i] else GRAY,650)
    for a,(u,v) in points.items():
        bg = INK if a in 'ST' else BLUE if service(state) else GRAY
        box(p,u,v,34,32,bg)
        p.label(u,v+6,dict(S='上',T='下',R='右',L='左')[a],16,'white',650)


def route():
    bed,w = example(1)
    p = heading(1200,683,'材料块 2660   /   t = 1   /   右侧高压',
                '乙从上往下，接回来的水从右往左',
                '橙色底线是乙走的路。蓝绿色箭头是回水，灰色实线仍有料但无回水，虚线是干段。字母旁为当晨库存。')
    p.line(37,161,1163,161)
    for j,(h,m) in enumerate(zip(w.states,w.moves)):
        x = 174+284*j
        if j:
            p.line(x-142,186,x-142,525)
        p.label(x,202,['断开','第一次接回','左侧只靠 c','乙再走 bd'][j],23,INK,650)
        f = mixing(tuple(int(x>0) for x in h),'R',4)
        pipes(p,x,346,h,m,f)
        p.label(x,488,f'第 {j} 晨     乙走 '+('bd' if m=='R' else 'e'),19,INK,600)
        p.label(x,521,'水量 '+str(f.water)+'    留料 '+label(f.film),18,BLUE if f.water else GRAY,550)
    p.rect(36,553,1128,100,CLOUD)
    issue(p,59,593,'后三晨循环')
    p.label(239,592,'先保住 b 的一份，再保住 c 的一份。乙回到 bd，溢料让两侧重新充足。',20,INK,500,'start')
    p.label(59,628,'如果水照流、截留物全外排，库存依次为 03035、36666、03366、00066。最后只有 e 能走。',18,GRAY,500,'start')
    return p.svg()


def cells(p,x,y,vals,emph,color):
    for j,value in enumerate(vals):
        hi = j in emph
        box(p,x+56*j,y,47,48,(SEA if color==BLUE else SUN) if hi else CLOUD)
        p.label(x+56*j,y+8,value,24,color if hi else INK,700 if hi else 500)


def contrast():
    bed,w = example(2)
    r = read_one('proofs',n='2660',t='2',level='2',kind='gaps')
    copy = [tuple(map(int,x)) for x in r['inventory'].split(',')]
    carried = [tuple(map(int,x)) for x in r['coating'].split(',')]
    assert copy[2]==w.states[2]
    p = heading(1170,645,'材料块 2660   /   t = 2   /   配平见证',
                '总量同为 14，救路多得一份，左端反而断了',
                '两边从 04366 出发，乙都走 e。今晚原有一份料能留下。将它从 c 改投 b，看次晨还有哪一段能碰到左端。')
    p.line(37,165,1133,165)
    for x,txt in [(97,'来源'),(329,'今晚投料'),(670,'次晨库存'),(910,'左右'),(1050,'乙路及费用')]:
        p.label(x,204,txt,19,GRAY,600)
    for x in [217,558]:
        for j,k in enumerate(NAMES):
            p.label(x+56*j,235,k,18,GRAY,550)
    for i,(paint,after) in enumerate([(coating(w.states[2],('R',4)),w.states[3]),(carried[2],copy[3])]):
        y,col = 284+i*99,[BLUE,GOLD][i]
        assert bed.settle(copy[2],'I',paint)==after and sum(after)==14
        assert choose(after,2)=='R' and service(after)==(i==0)
        p.label(97,y+7,['真水','等量改位'][i],21,col,650)
        cells(p,217,y,paint,[2-i],col)
        cells(p,558,y,after,[1,2],col)
        p.label(499,y+8,'→',27,GRAY,600)
        p.label(910,y+7,'仍通' if service(after) else '断开',22,col,700)
        p.label(1050,y+7,'bd   '+str(10*(after[1]+after[3])+1),21,INK,650)
    p.line(37,443,1133,443)
    issue(p,38,489,'a 已干，左端只剩 c')
    p.label(38,527,'真水让 b、c 各留一份。等量改位让 b 有两份，c 却归零。乙照旧走 bd，两边次晨都回到 36666。',19,INK,500,'start')
    p.rect(36,555,1098,60,SEA)
    p.label(56,593,'按这份外供日历重复，乙走法、进料、净增和库存总量逐日相同，内部连通却每三晨少一晨。',19,BLUE,650,'start')
    return p.svg()


def tables():
    return {'route.svg':route(),'balance.svg':contrast()}
