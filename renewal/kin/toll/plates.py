"""Reproducible scientific diagrams for the two-price pair and the three-list witness."""
from html import escape
import sys
import xml.etree.ElementTree as ET
from . import relay, world as w, theory as th, first as f, pages
from .surface import require

INK='#112F41'
MID='#466374'
BLUE='#145D84'
AMBER='#93450B'
BG='#F6F6F0'
SOFT='#DDDEDA'
CAPTION='#455B68'
TEAL='#006E65'


class Plate:
    def __init__(self,height,title,alt):
        self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{height}" viewBox="0 0 1120 {height}" role="img" aria-labelledby="tit note">',
                  '<title id="tit">'+escape(title)+'</title><desc id="note">'+escape(alt)+'</desc>',
                  '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft Yahei, sans-serif">',
                  f'<rect x="0" y="0" width="1120" height="{height}" fill="{BG}"/>']
        self.txt(42,62,title,33,INK,'start',650)

    def txt(self,x,y,text,size=21,color=INK,anchor='start',weight=450):
        self.svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(str(text))}</text>')

    def rule(self,y):
        self.svg.append(f'<path d="M42 {y}H1078" stroke="#BECBCB" stroke-width="1.5"/>')

    def dot(self,x,y,s,kind=None,r=19):
        c=INK if kind is None else BLUE if kind else AMBER
        if kind is False:
            self.svg.append(f'<rect x="{x-r}" y="{y-r}" width="{2*r}" height="{2*r}" fill="{c}" rx="5"/>')
        else:
            self.svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
        self.txt(x,y+7,s,21,'#FFFFFF','middle',630)

    def join(self,x,y,s,t,side=None):
        self.svg.append(f'<path d="M{x} {y}h59" stroke="{MID}" stroke-width="3"/>')
        for i,z in enumerate((s,t)):
            self.dot(x+59*i,y,z,None if side is None else z in side)

    def end(self):
        raw='\n'.join(self.svg+['</g>','</svg>',''])
        ET.fromstring(raw)
        return raw


def price(h):
    a,b=(f.describe(k,h[k]) for k in ('18-CB','18-RB'))
    require(a['z']==b['z'] and a['score']==b['score']==94 and a['hits']==0 and b['hits']==4,
            'different visits')
    layout=w.layout(18)
    left=a['action'].split()[0]
    nxt=w.displayed(18,2,a['z'])
    other=''.join(z for z in w.ABC[1] if z not in left)
    require(left=='ABCDJ' and nxt=='QRTUV','different displayed cuts')
    p=Plate(625,'同得 94 分，一边四对都在槽内，另一边四对全部跨槽',
            '两人选了同样的分组，各用免费工艺。全体工艺留下四对跨组接触，槽内工艺留下四对组内接触。')
    p.txt(42,101,'种子 18 · 同一侧的两位新人，题面只交换了哪种工艺要付一分。圆形和方形分别标出两槽。',20,MID)
    p.rule(127)
    p.txt(42,183,'两人同样装槽',22,INK,'start',600)
    for j,group in enumerate((left,other)):
        for i,item in enumerate(group):
            p.dot(310+358*j+56*i,176,item,not j,21)
    p.txt(1076,183,'每槽 5 件',20,CAPTION,'end')
    p.rule(225)
    p.txt(42,263,'实际免费工艺',19,MID)
    p.txt(301,263,'工件接触与换名后的清单',19,MID)
    p.txt(1077,263,'原分组放回去',19,MID,'end')
    for j,row in enumerate((a,b)):
        y=322+j*136
        p.txt(42,y-4,row['id']+'  ·  '+row['printed'],21,MID)
        p.txt(42,y+34,'各槽分别取' if row['local'] else '十件一起取',23,INK,'start',620)
        for i,link in enumerate(w.print_edges(row['edges'],layout['names'][1])):
            x=307+i*144
            p.join(x,y,*link,left)
            remap=''.join(sorted(layout['names'][2][layout['names'][1].index(c)] for c in link))
            p.txt(x+29,y+55,remap,20,CAPTION,'middle',500)
        p.txt(1075,y+7,str(row['hits'])+' / 4 对',30,TEAL if j else AMBER,'end',650)
        p.txt(1075,y+47,'可得 '+str(20+row['hits'])+' 分',21,MID,'end')
        p.rule(y+80)
    p.txt(42,582,'下一班只见换名后的四对。若交出同一分组的方形侧 QRTUV，一张清单值 20 分，另一张值 24 分。',21,INK)
    return p.end()


def three():
    witness=relay.gather()['example']
    p=Plate(662,'每两张都能找到唯一的过去，三张放在一起却无解',
            '三张清单。前两张唯一共同解为 06789，后两张为 02389，第一与第三张为 01368。')
    p.txt(42,102,'装置枚举的数学反例 · 每张清单只约束四对。工件编号保持一致，两个槽可以交换。',20,MID)
    p.rule(129)
    for i in range(3):
        y=186+i*81
        p.txt(42,y+8,'清单 '+str(i+1),23,INK,'start',600)
        for j,link in enumerate(witness['M'+str(i+1)]):
            p.join(263+j*155,y,*link)
        p.txt(1078,y+8,'允许 6 种分组',20,MID,'end')
    p.rule(402)
    for i,pair in enumerate(('12','23','13')):
        x=196+364*i
        p.txt(x,446,'清单 '+pair[0]+' 和 '+pair[1]+' 的唯一解',21,INK,'middle',600)
        z=witness['common'+pair]
        for j,s in enumerate((z,sorted(set(w.ALL)-set(z)))):
            for u,num in enumerate(s):
                p.dot(x+(u-2)*47,489+j*48,num,not j,18)
    p.rule(584)
    p.txt(42,632,'三个唯一解互相冲突。没有同一种分组，能同时让上面三张清单中的每一对都留在同一槽。',21,INK)
    return p.end()


def files(h):
    return {'price.svg':price(h),'triple.svg':three()}


if __name__=='__main__':
    th.save(files(pages.replay(1,strict='--partial' not in sys.argv)),'--write' in sys.argv)
