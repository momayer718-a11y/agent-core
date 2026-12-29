"""Direct daily balances and two static figures derived from those ledgers."""
from html import escape
from calendar_check import Diary
from tracks import table

CASES = (
    ('fading', '02 13 04', '24 23 13', '', '13'),
    ('earlier', '02 02 13 14', '23 24 02 03', '', '02'),
    ('later', '02 02 03 04', '12 34 13 12', '', '02'),
    ('new', '02 02 13 14', '23 24 02 03', '04 04 12 04', '02'),
    ('payers', '02 02 03 03', '04 23 12 13', '14 24 34 34', '02'))


def diaries():
    result = {}
    for name,p,f,new,watch in CASES:
        L = len(p.split())+1
        closure = 0 if name=='fading' else L+1
        cal = Diary(5,L,5,16) if not closure else Diary(5,L,257,512)
        for arm in ('experienced','control'):
            first = '' if arm=='experienced' else '01'
            entries = (['01']+['']*(L-1)+['01']+p.split()+[first]+f.split()+
                       ['']*closure+['01']+p.split()+['']+(new or f).split())
            book = {}
            for t,job in enumerate(entries,-2*L):
                book,log = cal.run(book,t,[job])
                path,cost,graph,reach = log[0]
                result[name,arm,t] = (job,' '.join(sorted(path)),cost,' '.join(sorted(graph)),
                                      int('01' in reach),watch,book.get(watch,0),1 << (t+2*L))
    return result


INK = '#162F41'
SUB = '#405F71'
LINE = '#CBD8DF'
PALE = '#EFF4F6'
BLUE = '#2C5E89'
TEAL = '#007563'
BROWN = '#A54421'
WHITE = '#FFFFFF'


class Figure:
    def __init__(self,w,h,title,desc):
        self.lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
                      f'width="{w}" height="{h}" role="img" aria-labelledby="title desc">',
                      '<title id="title">'+escape(title)+'</title>',
                      '<desc id="desc">'+escape(desc)+'</desc>',
                      '<g font-family="PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif">']
        self.box(0,0,w,h,WHITE)

    def box(self,x,y,w,h,c,r=0):
        self.lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')

    def text(self,x,y,s,size=20,c=INK,anchor='start',bold=0):
        self.lines.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                          f'font-weight="{700 if bold else 400}" fill="{c}">{escape(str(s))}</text>')

    def line(self,x,y,a,b,c=LINE,width=2,dash=False):
        dotted = ' stroke-dasharray="5 5"' if dash else ''
        self.lines.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{c}" '
                          f'stroke-width="{width}"{dotted}/>')

    def node(self,x,y,label):
        self.lines.append(f'<circle cx="{x}" cy="{y}" r="15" fill="{WHITE}" stroke="{INK}" '
                          'stroke-width="2"/>')
        self.text(x,y+6,label,17,INK,'middle',1)

    def finish(self):
        return '\n'.join(self.lines+['</g>','</svg>',''])


def map_figure(data):
    title = '02 多留一晚，连接提前两晚稳定下来'
    fig = Figure(1300,760,title,'两侧第一晚都通。对照第二晚失去 02，第三晚才重新接通。')
    fig.text(38,51,title,31,INK,bold=1)
    fig.text(39,90,'同一批行程，每晚收工、消散后看 0 和 1 是否相通。虚线表示 02 已消失。',21,SUB)
    fig.box(628,113,208,382,'#FFF3DD',14)
    for j in range(5):
        center = 292+j*220
        job = data['earlier','control',16+j][0]
        fig.text(center,152,'缺席当晚' if not j else '第'+str(j)+'晚   '+job,22,INK,'middle',1)
        for row,arm in enumerate(('experienced','control')):
            y = 203+166*row
            record = data['earlier',arm,16+j]
            graph = record[3].split()
            points = {v:(center-81+54*i,y) for i,v in enumerate('0231')}
            points['4'] = (center+81,y+54)
            assert set(graph) <= {'02','23','13','14'}
            for edge in graph:
                fig.line(*points[edge[0]],*points[edge[1]],TEAL if edge=='02' and j==2 else SUB,6)
            if '02' not in graph:
                fig.line(*points['0'],*points['2'],BROWN,3,True)
            for vertex,(x,z) in points.items():
                fig.node(x,z,vertex)
            label = '通' if record[4] else '断'
            if j==3:
                label += '  ·  花 '+str(record[2])
            elif j==2:
                label += '  ·  '+('02 留下' if '02' in graph else '02 消失')
            fig.text(center-22,y+60,label,19,TEAL if record[4] else BROWN,'middle',1)
    fig.line(38,312,1260,312)
    for i,(first,second) in enumerate((('经历过','第一次缺席'),('此前准时','同时对照'))):
        fig.text(40,217+166*i,first,23,INK,bold=1)
        fig.text(40,250+166*i,second,19,SUB)
    fig.line(38,515,1260,515)
    fig.text(40,562,'第二晚的分界',24,INK,bold=1)
    fig.text(234,561,'放大复市后最近一次踩过 02 时，旧印余量超出 1/2 的部分。每单位为 1/131072。',20,SUB)
    x0 = 250
    for i,arm in enumerate(('experienced','control')):
        num,den = data['earlier',arm,13][-2:]
        length = (num*131072)//den-3*65536
        assert length==(387,227)[i]
        y = 612+60*i
        fig.text(41,y+25,('经历过缺席','此前准时')[i],20,INK)
        fig.box(x0,y,960,34,PALE,4)
        fig.box(x0,y,2*length,34,(TEAL,BLUE)[i],4)
        fig.text(x0+2*length-12,y+24,length,19,WHITE,'end',1)
    fig.line(x0+512,603,x0+512,717,BROWN,3)
    fig.text(x0+512,741,'门槛 256',19,BROWN,'middle',1)
    return fig.finish()


def payer_figure(data):
    title = '同样合计 6，最后一位却多付了 2'
    fig = Figure(1140,370,title,'连续两笔 34，实验组各付 3，对照先付 5 再付 1。')
    fig.text(38,51,title,30,INK,bold=1)
    fig.text(39,91,'全新订单的最后两趟都要从 3 到 4。色块长度对应这位行人付出的价格。',20,SUB)
    for i,arm in enumerate(('experienced','control')):
        y = 126+i*85
        x = 212
        fig.text(39,y+39,('经历过缺席','此前准时')[i],22,INK,bold=1)
        for j in (19,20):
            job,_,paid = data['payers',arm,j][:3]
            assert job=='34'
            fig.box(x,y,paid*132,60,TEAL if j==19 else BLUE)
            fig.text(x+paid*66,y+38,('前一位  ' if j==19 else '后一位  ')+str(paid),
                     20,WHITE,'middle',1)
            x += paid*132
        fig.text(1035,y+39,'共 6',22,INK,bold=1)
        assert x==1004
    fig.text(40,331,'对照的前一位花 5 直接开路，后一位只花 1。经历过缺席的两位都沿三段旧路走。',20,SUB)
    return fig.finish()


def exhibits():
    data = diaries()
    return {'diary.csv': table('sample,arm,day,job,route,cost,visible,connected,watch,numerator,denominator',
                               [(*k,*v) for k,v in data.items()]),
            'nights.svg': map_figure(data),'payers.svg':payer_figure(data)}
