"""Render static, local diagrams from the arithmetic and the sealed tables."""
from csv import DictReader
from pathlib import Path
from html import escape
from math import log2


INK = '#162e43'
MUTED = '#445f70'
TEAL = '#006e68'
CLAY = '#a94419'
BORDER = '#cfdee2'
STONE = '#e4ebef'
PALE = '#ecf6f4'
WARM = '#fcf1e9'
WHITE = '#ffffff'


class Figure:
    def __init__(self,width,height,title):
        self.s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"'
                  f' width="{width}" height="{height}" role="img">',
                  f'<title>{escape(title)}</title>']
        self.box(0,0,width,height,WHITE)
        self.text(42,54,title,30,INK,700)

    def text(self,x,y,txt,size=19,color=INK,bold=400,anchor='start'):
        self.s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" '
                      f'font-family="sans-serif" font-size="{size}" font-weight="{bold}" '
                      f'fill="{color}">{escape(str(txt))}</text>')

    def box(self,x,y,w,h,color,r=0):
        self.s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def line(self,x,y,u,v,col=BORDER,width=1,dash=''):
        attr = f' stroke-dasharray="{dash}"' if dash else ''
        self.s.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" '
                      f'stroke="{col}" stroke-width="{width}"{attr}/>')

    def dot(self,x,y,r,col):
        self.s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>')

    def make(self):
        return '\n'.join(self.s+['</svg>',''])


def data(filename):
    with Path(__file__).with_name(filename).open() as f:
        return list(DictReader(f))


def inputs():
    f = Figure(1120,438,'门号各出现一次，回去的位置却可以不同')
    f.text(42,93,'17 间完整线，同一棵已校准的树。两条记录均从 8 号启动，票数达到 18 就报 1 并减去 18。',19,MUTED)
    xs = [110,326,534,748,980]
    labels = ['起始票数','第一拍','第一次回接','第二拍','第二次回接']
    for x,label in zip(xs,labels):
        f.text(x,148,label,19,MUTED,500,'middle')
    pairs = []
    for row,(votes,ink,pale) in enumerate(((5,TEAL,PALE),(10,CLAY,WARM))):
        b,v = divmod(votes+8,18)
        j = (5,13)[b]
        c,u = divmod(v+j,18)
        p = (2,16)[c]
        pairs.append((b,c,j,p))
        y = 198+92*row
        vals = [votes,f'门 {b}  ·  余 {v}',f'去 {j} 号',f'门 {c}  ·  余 {u}',f'去 {p} 号']
        for i,(x,txt) in enumerate(zip(xs,vals)):
            radius = 64 if i==0 else 86
            f.box(x-radius,y-30,2*radius,60,ink if i in (2,4) else pale,8)
            f.text(x,y+8,txt,22,WHITE if i in (2,4) else ink,700,'middle')
            if i:
                left,right = xs[i-1]+(64 if i==1 else 86),x-radius
                f.line(left,y,right-6,y,MUTED,2)
                f.line(right-12,y-5,right-6,y,MUTED,2)
                f.line(right-12,y+5,right-6,y,MUTED,2)
    assert pairs==[(0,1,5,16),(1,0,13,2)]
    f.line(42,350,1078,350)
    f.text(42,388,'两次回接后，树内所有挡板的朝向完全相同。保留来路让门号次序改变了接点的组合。',20,INK,600)
    return f.make()


def placement():
    rows = data('placement.csv')
    f = Figure(1120,730,'管线不动，两种摆法越走越远')
    f.text(42,94,'每棵树只翻底层的一半。下方是 255 间时一棵树的一圈，浅格为小步，深格为大步。',19,MUTED)
    for i,(label,col,seq) in enumerate([('成段',TEAL,'0'*8+'1'*16+'0'*8),
                                         ('交错',CLAY,'01'*8+'10'*8)]):
        y = 137+i*43
        f.text(42,y+8,label,21,col,700)
        for j,b in enumerate(seq):
            f.box(139+29*j,y-13,25,26,col if b=='1' else STONE,3)
    f.line(42,220,1078,220)
    f.text(42,260,'保证分开所需门号数',22,INK,700)
    f.text(1074,260,'纵轴每升一格乘 4',17,MUTED,400,'end')
    xs = [176,432,688,944]
    def ordinate(v):
        return round(622-(log2(v)-5)*22,3)
    for power in range(5,20,2):
        number = 2**power
        y = ordinate(number)
        f.line(130,y,1075,y)
        f.text(110,y+6,f'{number:,}',17,MUTED,400,'end')
    for j,row in enumerate(r for r in rows if r['case']=='block'):
        f.text(xs[j],663,f"{int(row['n']):,}",19,INK,600,'middle')
    f.text(560,707,'房间数 n，下一档的 n + 1 是上一档的 8 倍',17,MUTED,400,'middle')
    for case,col in (('block',TEAL),('mix',CLAY)):
        values = [int(r['required']) for r in rows if r['case']==case]
        for j in range(3):
            f.line(xs[j],ordinate(values[j]),xs[j+1],ordinate(values[j+1]),col,3,
                   '9 6' if case=='mix' else '')
        for x,v in zip(xs,values):
            y = ordinate(v)
            f.dot(x,y,9,WHITE)
            f.dot(x,y,6,col)
            f.text(x,y+(28 if case=='block' else -16),f'{v:,}',20,col,700,'middle')
    return f.make()


def actions():
    rows = [r for r in data('cycles.csv') if r['n']=='65535']
    f = Figure(1210,618,'只看整圈的多数，会漏掉执行段已经失去的区别')
    f.text(42,93,'65,535 间，截取重复后的一整圈。每格是一拍，深色报 1，浅色报 0。',19,MUTED)
    for x,label in [(42,'动作接线'),(178,'形状'),(242,'定位 20 拍'),(495,'动作 40 拍'),
                    (997,'动作中的 1'),(1110,'整圈的 1')]:
        f.text(x,154,label,18,MUTED,600)
    f.line(42,171,1170,171)
    for i,(name,r) in enumerate(zip(('原接线','换第一块','换前两块'),rows,strict=True)):
        y = 206+i*118
        if i==1:
            f.box(25,y-30,1160,101,'#fff7e7',8)
        f.text(42,y+28,name,20,INK,700)
        for j,(txt,side,col) in enumerate((('长线','line_',TEAL),('短线','short_',CLAY))):
            pos = y+42*j
            f.text(178,pos+7,txt,18,col,600)
            word = r[side+'steady_word']
            for k,v in enumerate(word):
                f.box(242+12*k+(13 if k>=20 else 0),pos-14,10,28,col if v=='1' else STONE,2)
            for x,key in [(1041,'action_ones'),(1147,'steady_ones')]:
                f.text(x,pos+8,r[side+key],23,col,700,'middle')
    f.line(42,534,1170,534)
    f.text(42,578,'换第一块后，两边的动作都是 20 次报 1。整圈仍是 36 对 22，差异全部来自定位。',21,INK,600)
    return f.make()


def outputs():
    return {'order.svg':inputs(),'placement.svg':placement(),'actions.svg':actions()}


if __name__=='__main__':
    import sys
    sys.stdout.write(outputs()[sys.argv[1]])
