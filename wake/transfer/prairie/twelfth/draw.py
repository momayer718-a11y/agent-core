"""Static diagrams drawn from the recorded alternatives, actions and outcomes."""
from csv import DictReader
from fractions import Fraction
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
INK,SLATE,LINE = '#162E45','#496478','#D1DDE3'
TEAL,GOLD,RED = '#00756E','#A15909','#AD3F27'
LIGHT = '#F2F6F8'


def read(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8') as data:
        return list(DictReader(data))


class Figure:
    def __init__(self,title,subtitle,h):
        self.texts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="{h}" '
                      f'viewBox="0 0 1180 {h}" role="img">',
                      f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>']
        self.rect(0,0,1180,h,LIGHT,0)
        self.text(38,56,title,34,INK,700)
        self.text(39,96,subtitle,20,SLATE)

    def rect(self,x,y,w,h,fill,r=12):
        self.texts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def text(self,x,y,label,size=20,ink=INK,bold=400,align='start'):
        self.texts.append(f'<text x="{x}" y="{y}" font-family="Arial,PingFang SC,Microsoft YaHei,sans-serif" '
                          f'font-size="{size}" fill="{ink}" font-weight="{bold}" '
                          f'text-anchor="{align}">{escape(str(label))}</text>')

    def line(self,x,y,a,b,ink=LINE,w=2):
        self.texts.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" '
                          f'stroke="{ink}" stroke-width="{w}" stroke-linecap="round"/>')

    def circle(self,x,y,r,color,edge,w=2):
        self.texts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" '
                          f'stroke="{edge}" stroke-width="{w}"/>')

    def finish(self):
        return '\n'.join(self.texts+['</svg>',''])


def twins():
    trial = next(r for r in read('first') if r['kind']=='strained_twin')
    assert trial['start']=='2' and trial['frame']=='A'
    pair = trial['wiring'],trial['alternative']
    track = {int(r['t']):r for r in read('paths') if r['policy']=='three' and r['class']=='open_win'}
    assert all(r['wiring']==pair[0] and r['start']=='2' for r in track.values())
    assert track[5]['previous_drag']=='000000010' and track[6]['locked']==pair[0]
    fig = Figure('两套接线，同一段运动','每个圆是一块板。板 2 只弹一次。蓝线是已确认的弹簧，橙线是两套解释有分歧的地方。',795)
    for m,pattern in enumerate(pair):
        dx = 34+m*565
        fig.rect(dx,126,546,365,'white')
        fig.text(dx+23,169,('接法一    0—5 和 1—4','接法二    0—4 和 1—5')[m],23,INK,700)
        fig.text(dx+523,168,pattern,18,SLATE,400,'end')
        xy = [(dx+205,436),(dx+394,436),(dx+300,227),(dx+92,227),(dx+205,315),(dx+394,315)]
        for k,bit in enumerate(pattern):
            if bit=='0':
                continue
            a,j = divmod(k,3)
            u,v = xy[a],xy[j+3]
            if pair[0][k]!=pair[1][k]:
                fig.line(*u,*v,'white',13)
                fig.line(*u,*v,GOLD,5)
            else:
                fig.line(*u,*v,'#236399',5)
        for i,(x,y) in enumerate(xy):
            color = TEAL if i in (4,5) else INK if i in (0,1) else '#236399'
            if i==2:
                fig.circle(x,y,31,'#E9F3FF','#A5C9E7',3)
            fig.circle(x,y,23,color,color)
            fig.text(x,y+8,i,23,'white',700,'middle')
        fig.text(dx+345,233,'释放处',17,'#236399',600)
        fig.text(dx+23,321,'4 和 5 同动',18,TEAL,600)
        fig.text(dx+23,442,'0 和 1 同动',18,INK,600)
    fig.rect(34,510,1111,250,'white')
    fig.text(57,553,'只在已确认的 2—4 连接上制动一次',23,INK,700)
    fig.text(1119,552,'以接法一为例',18,SLATE,400,'end')
    for k,(t,desc,note) in enumerate([(1,'3、4、5 同步','另外六个接头待判'),
                                      (4,'只剩 4、5 持续同步','板 2 让连接 2—4 制动'),
                                      (5,'4 和 5 分开','仍有两套接法'),
                                      (6,'0 和 1 的反应分开','认出 0—5 和 1—4')]):
        x = 58+272*k
        if k:
            fig.line(x-17,581,x-17,735,LINE,1)
        fig.text(x,600,f'第 {t} 拍',17,SLATE,600)
        fig.text(x,639,desc,20,INK,700)
        fig.text(x,673,note,18,SLATE)
        fig.text(x,718,'相容接线数   '+track[t]['equals'],19,TEAL,700)
    return fig.finish()


def rates():
    drag,local = read('braking'),read('policies')
    before = sum(int(r['runs'])-int(r['decided']) for r in read('progress')
                 if r['t']=='24' and r['connected']=='1')
    assert before==480
    fig = Figure('在原本分不开的 480 组里，哪些做法有用？',
                 '横条是完全辨清九个接头的比例。各行按自己的全部粗糙配置或本地口序等权计算。',718)
    fig.rect(34,126,1112,552,'white')
    fig.text(58,172,'对同动的处理',19,SLATE,600)
    fig.text(895,172,'辨清比例',19,SLATE,600,'end')
    fig.text(1119,172,'每组计入的配置数',18,SLATE,600,'end')
    for k in range(5):
        x = 315+k*112
        fig.line(x,190,x,615,LINE,1)
        fig.text(x,171,f'{k*25}%',16,SLATE,400,'middle')
    modes = [('rough','第六拍，全部粗糙'),('uniform_bits','第六拍，粗糙配置穷举'),
             ('together','连续三次，整组制动'),('first','马上选一个'),
             ('three','连续三次，只选一个'),('six','只在第六拍选一个'),('ungated','允许选未确认接头')]
    for k,(key,name) in enumerate(modes):
        group = [r for r in (drag if k<2 else local) if r['cohort']=='open' and r['policy']==key
                 and r.get('t','13')=='13']
        den = sum(int(r['runs']) for r in group)
        pct = Fraction(sum(int(r['decided']) for r in group),den)
        y = 219+59*k
        if k==2:
            fig.line(60,y-29,1118,y-29,LINE,1)
        color = TEAL if key=='three' else RED if pct==0 else '#37658A'
        fig.text(59,y+7,name,20,color if key=='three' else INK,700 if key=='three' else 400)
        if pct:
            fig.rect(315,y-11,float(round(448*pct,2)),22,color,4)
        else:
            fig.circle(315,y,5,RED,RED,1)
        fig.text(895,y+7,f'{float(100*pct):.2f}%',21,color,700,'end')
        fig.text(1117,y+7,f'{den//before:,}',20,SLATE,400,'end')
    fig.text(58,650,'前两行只让已确认且邻近疑点的接头制动。后五行由板自己比较同动读数。',18,SLATE)
    return fig.finish()


def figures():
    return (('twins.svg',twins()),('choices.svg',rates()))


if __name__=='__main__':
    for name,data in figures():
        (HERE/name).write_text(data,encoding='utf-8')
