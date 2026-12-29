"""Generate local, static scientific figures from the reported measurements."""
from csv import DictReader
from html import escape
from pathlib import Path
import sys

INK = '#173448'
TEXT = '#476174'
GREEN = '#006d63'
RUST = '#a8401b'
GRAY = '#d4dfe5'
SOFT = '#f1f5f7'
MINT = '#e0f2ec'
PEACH = '#fcebe0'
WHITE = '#ffffff'


def table(name):
    with Path(__file__).with_name(name+'.csv').open(encoding='utf-8') as f:
        return list(DictReader(f))


class Chart:
    def __init__(self,h,title,subtitle):
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" '
                    f'viewBox="0 0 1200 {h}" role="img"><title>{escape(title)}</title>']
        self.box(0,0,1200,h,WHITE)
        self.txt(42,55,title,31,INK,700)
        self.txt(42,94,subtitle,19,TEXT)

    def box(self,x,y,w,h,color,r=0):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def dot(self,x,y,r,color):
        self.out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def txt(self,x,y,value,size=19,col=INK,bold=400,align='start'):
        self.out.append(f'<text x="{x}" y="{y}" font-family="sans-serif" font-size="{size}" '
                        f'font-weight="{bold}" text-anchor="{align}" fill="{col}">{escape(str(value))}</text>')

    def center(self,x,y,value,size=19,col=INK,bold=400):
        self.txt(x,y,value,size,col,bold,'middle')

    def line(self,x,y,a,b,col=GRAY,w=1,dash=''):
        extra = f' stroke-dasharray="{dash}"' if dash else ''
        self.out.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{col}" '
                        f'stroke-width="{w}" stroke-linecap="round"{extra}/>')

    def arrow(self,x,y,w=29):
        self.line(x,y,x+w,y,TEXT,2)
        for s in (-1,1):
            self.line(x+w-7,y+s*6,x+w,y,TEXT,2)

    def svg(self):
        return '\n'.join(self.out+['</svg>',''])


def trial():
    f = Chart(737,'同样两种起点，可以一直报同样的点名，也能在测试中分开',
              '九点环只看 0、3、6。每格从左到右列出这三个点后面的票数，每段最多三票。')
    pair = next(r for r in table('words') if r['n']=='9' and r['sensors']=='036'
                and r['K']=='4' and r['L']=='5')
    assert pair['prefix']+pair['loop']=='000360'
    for idx,(title,sequence) in enumerate([('任由合法动作发生',pair['prefix']+pair['loop']),
                                           ('从同样的段票数出发，重复请求 0、3、0','030030')]):
        y = 148+289*idx
        f.txt(42,y,title,22,INK,700)
        f.center(189,y+48,'初始',18,TEXT)
        for j,z in enumerate(sequence):
            x = 189+(j+1)*151
            f.center(x,y+48,('看到 ' if not idx else '请求 ')+z,18,TEXT,500)
        for vote in (4,5):
            pos = y+91+(vote-4)*64
            f.txt(42,pos+7,str(vote)+' 票',20,INK,600)
            q = [3,vote-3,0]
            for j,z in enumerate(' '+sequence):
                x = 189+j*151
                if j:
                    f.arrow(x-88,pos,22)
                if j:
                    i = int(z)//3
                    if not q[i] or q[i-1]==3:
                        f.box(x-60,pos-23,120,46,RUST,8)
                        f.center(x,pos+7,'拒绝',20,WHITE,700)
                        assert idx and j==vote+1
                        break
                    q[i] -= 1
                    q[i-1] += 1
                echo = not idx and j in (3,6)
                f.box(x-60,pos-23,120,46,MINT if echo else SOFT,7)
                for s,value in enumerate(q):
                    f.center(x+(s-1)*34,pos+8,value,23,GREEN if echo else INK,700)
                if echo:
                    assert q==[0,vote-3,3]
        if not idx:
            f.txt(42,y+216,'每行的两个绿色格相同。此后 3、6、0 可以一直重复，两种总数都能做到。',19,GREEN,600)
            f.line(42,y+244,1157,y+244)
        else:
            f.txt(42,y+214,'四票时，点 3 后面没有票。五票时，点 3 还能动，下一次轮到点 0，去处却已满。',19,RUST,600)
    f.txt(42,706,'这里按原环上的点名写请求。把 0、3、6 依次改叫 0、1、2，就是循环测试 0、1、0。',17,TEXT)
    return f.svg()


def selection():
    f = Chart(521,'三个接点中，哪一个可以动？',
              '两侧的标记相同就能发起动作。每走一段，翻动经过的标记。绿色圆表示当前合格的接点。')
    records = {(r['tags'],int(r['from'])):r for r in table('equality') if r['version']=='base'}
    tag = [0,0,0]
    for j,(title,sub,i,edge) in enumerate([
        ('三处都能动','任取甲，翻甲乙之间',0,0),
        ('只剩丙','丙翻丙甲之间',2,2),
        ('轮到甲','甲翻甲乙之间',0,0),
        ('轮到乙','下一步从乙继续',1,None)]):
        x = 160+j*292
        f.center(x,150,title,21,INK,700)
        pts = [(x,211),(x+87,347),(x-87,347)]
        coords = [(x+43,279),(x,347),(x-43,279)]
        code = ''.join(map(str,tag))
        assert (code,i) in records
        for k in range(3):
            f.line(*pts[k],*pts[(k+1)%3],RUST if edge==k else TEXT,5)
            a,b = coords[k]
            f.box(a-17,b-18,34,36,PEACH if edge==k else SOFT,5)
            f.center(a,b+8,tag[k],22,RUST if edge==k else INK,700)
        for k,(a,b) in enumerate(pts):
            ok = tag[k]==tag[k-1]
            f.dot(a,b,27,GREEN if ok else GRAY)
            f.center(a,b+8,'甲乙丙'[k],21,WHITE if ok else INK,700)
        f.center(x,416,sub,18,RUST if j<3 else TEXT,600)
        if j<3:
            f.arrow(x+129,267,34)
            tag[edge] ^= 1
    f.line(42,448,1158,448)
    f.txt(42,489,'三位全同时有个例外。甲把阶段写给乙，真正获得行动机会的是丙。此后每次都能传给走向的邻点。',19,INK,600)
    return f.svg()


def paths():
    f = Chart(649,'每次请求结束时都在同一处，实际却朝相反方向走',
              '九点四票，逐段展开一个稳定轮次。纵轴是累计净位移，每隔三段回到同一接点。横轴每步翻动一段标记。')
    rows = [r for r in table('trace') if r['K']=='4']
    x0,dx = 88,48
    xy = lambda i,h:(x0+i*dx,348-32*h)
    words = [[],[]]
    start = 0
    for j,row in enumerate(rows):
        left = x0+start*dx
        k = len(row['base_hops'])
        assert k==len(row['turn_hops'])
        right = left+k*dx
        middle = (left+right)//2
        if j%2==0:
            f.box(left,159,k*dx,320,SOFT)
        f.line(left,160,left,486,GRAY,1)
        f.center(middle,139,row['phase']+('成' if row['yes']=='1' else '拒'),16,
                 TEXT if row['yes']=='1' else RUST,600)
        f.center(right,518,row['land'],18,INK,700)
        for i,name in enumerate(('base_hops','turn_hops')):
            words[i].extend([1 if t=='+' else -1 for t in row[name]])
        start += k
    f.line(x0+start*dx,158,x0+start*dx,485)
    f.center(x0,518,0,18,INK,700)
    f.txt(x0+start*dx+22,518,'落点编号',17,TEXT,500)
    for h in range(-4,6):
        _,y = xy(0,h)
        f.txt(64,y+6,str(h),17,TEXT,400,'end')
        f.line(x0,y,x0+start*dx,y,TEXT if h==0 else GRAY,1)
    for i,steps in enumerate(words):
        color = RUST if i else GREEN
        coords = [xy(0,0)]
        p = 0
        for j,h in enumerate(steps):
            p += h
            assert -4<=p<=5
            dest = xy(j+1,p)
            f.line(*coords[-1],*dest,color,3 if i else 6,'6 6' if i else '')
            coords.append(dest)
        for a,b in coords:
            f.dot(a,b,3 if i else 5,color)
        assert p==(-1,5)[i]
        a,b = coords[-1]
        f.txt(a+22,b+8,('原走法  −1','对照    +5')[i],23,color,700)
    f.line(42,552,1158,552)
    f.txt(42,593,'两边都走了 19 段，最后都在 2 号接点。到每次落点为止，连各段标记翻过几次也完全相同。',20,INK,600)
    f.txt(42,627,'绿色实线为原走法，橙色虚线为等长对照。上方的“成”和“拒”分别表示请求成功和明确被拒。',17,TEXT)
    return f.svg()


def outputs():
    return {'trial.svg':trial(),'selection.svg':selection(),'paths.svg':paths()}


if __name__=='__main__':
    sys.stdout.write(outputs()[sys.argv[1]])
