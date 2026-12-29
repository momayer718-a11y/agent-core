"""Static explanatory drawings, assembled from the audited example and exact counts."""
from pathlib import Path
from html import escape
from csv import DictReader
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
INK = '#122D3F'
LINE = '#CBD9DF'
SOFT = '#536C7D'
TEAL = '#007A70'
RED = '#A83F28'
PAPER = '#F5F8F9'
W = 1180


class Figure:
    def __init__(self,height,title,description):
        self.data = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" '
                     f'width="{W}" height="{height}" role="img">',
                     f'<title>{escape(title)}</title><desc>{escape(description)}</desc>']
        self.box(0,0,W,height,PAPER)
        self.text(38,58,title,34,INK,700)
        self.text(39,97,description,20,SOFT)

    def box(self,x,y,w,h,color,r=0):
        self.data.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                         f'rx="{r}" fill="{color}"/>')

    def text(self,x,y,word,size=20,color=INK,weight=400,anchor='start'):
        self.data.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                         f'font-weight="{weight}" text-anchor="{anchor}" '
                         f'font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">'
                         f'{escape(str(word))}</text>')

    def line(self,x,y,a,b,color=LINE,width=2):
        self.data.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" '
                         f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    def dot(self,x,y,r,color,edge='none',w=0):
        self.data.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" '
                         f'stroke="{edge}" stroke-width="{w}"/>')

    def finish(self):
        return '\n'.join(self.data+['</svg>',''])


def dial(f,x,y,socket,active):
    color = TEAL if active else SOFT
    f.dot(x,y,35,'#E7F7F3' if active else '#FFFFFF',color,2)
    for i,(dx,dy) in enumerate([(0,-1),(1,0),(0,1),(-1,0)]):
        if socket==i:
            f.line(x,y,x+dx*26,y+dy*26,color,5)
            f.dot(x+dx*35,y+dy*35,12,color)
            f.text(x+dx*35,y+dy*35+6,i,17,'white',700,'middle')
        else:
            f.dot(x+dx*35,y+dy*35,4,LINE)
    f.dot(x,y,5,color)


def example():
    from audit import tick
    f = Figure(760,'八拍之后，拆掉接触件再发指令',
               '手工构造的四口例子。每行结束时四针都朝顺时针走，圆周上的数字是当前指向的位置。')
    f.box(32,126,692,596,'white',18)
    f.box(742,126,406,596,'white',18)
    for i in range(4):
        f.text(266+124*i,171,f'房间 {i}',19,INK,600,'middle')
    pose = ((0,1,2,3),0)
    for k,(label,word,short) in enumerate((('初始','','各指一处'),('第 2 拍','sb','左段滑、停'),
                                            ('第 4 拍','bb','中段停两次'),('第 8 拍','sbbb','右段滑、停三次'))):
        for ch in word:
            pose = tick(4,pose,(k-1,k),'slide' if ch=='s' else 'brake')
        assert pose[1]==0
        cy = 249+129*k
        f.line(53,cy-62,702,cy-62,LINE,1)
        f.text(56,cy-3,label,23,INK,700)
        f.text(56,cy+26,short,17,SOFT)
        if k:
            f.line(266,cy,266+124*k,cy,'#A8DCD1',8)
        for i,p in enumerate(pose[0]):
            dial(f,266+124*i,cy,p,k>0 and i<=k)
    f.text(769,174,'首尾从未直接接触',24,INK,700)
    f.text(769,213,'首房等到指定插口亮起，发一次脉冲。',19)
    f.text(769,244,'末房在自己亮着的位置动作。',19)
    for k,name in enumerate(('首房指定','末房动作')):
        y = 299+46*k
        f.text(770,y,name,18,SOFT)
        for j in range(4):
            f.dot(909+59*j,y-7,18,INK if k==0 else TEAL)
            f.text(909+59*j,y,j,19,'white',700,'middle')
    f.line(770,389,1119,389)
    f.text(769,437,'撤掉一段，保留八拍',23,INK,700)
    f.text(769,476,'其他接触照常比较。表中为首尾答对数。',18,SOFT)
    for k,name in enumerate(('保留三段','去掉左段','去掉中段','去掉右段')):
        f.text(771,527+45*k,name,20,INK)
        f.text(1114,527+45*k,'4 / 4' if k==0 else '0 / 4',22,TEAL if k==0 else RED,700,'end')
    return f.finish()


def times():
    f = Figure(660,'两种反应单独用都有上限，混用后仍要等',
               '四口链的三段都允许滑动。横条表示随机接触 256 拍后全网成功的比例，右侧列出最终比例。')
    rows = {}
    with (ROOT/'timing.csv').open(encoding='utf-8') as stream:
        for r in DictReader(stream):
            if r['mask']=='111' and r['ticks']=='256':
                p = Fraction(int(r['a']),int(r['b']))
                rows[p] = Fraction(int(r['network']),int(r['total']))
    f.box(32,125,1116,496,'white',18)
    f.text(60,169,'失配时滑动概率',19,INK,700)
    f.text(949,169,'256 拍',19,INK,700,'end')
    f.text(1116,169,'最终',19,INK,700,'end')
    for i in range(5):
        x = 255+145*i
        f.line(x,191,x,580,LINE,1)
        f.text(x,168,f'{25*i}%',17,SOFT,400,'middle')
    for i,(p,rate) in enumerate(sorted(rows.items())):
        y = 219+i*56
        pure = p in (0,1)
        name = '0  全停' if p==0 else '1  全滑' if p==1 else str(p)
        color = RED if pure else TEAL
        f.text(61,y+7,name,21,INK,600)
        f.box(255,y-12,float(round(580*rate,2)),24,color,5)
        f.text(956,y+7,f'{float(100*rate):.2f}%',20,color,700,'end')
        f.text(1116,y+7,'12.5%' if pure else '100%',21,INK,600,'end')
    return f.finish()


def figures():
    yield 'eight.svg',example()
    yield 'time.svg',times()


if __name__=='__main__':
    for name,svg in figures():
        (ROOT/name).write_text(svg,encoding='utf-8')
