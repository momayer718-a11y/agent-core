"""Two static figures derived from the archived trajectories."""
from csv import DictReader
from fractions import Fraction as Q
from html import escape
from pathlib import Path
from math import hypot

ROOT = Path(__file__).resolve().parent
INK,QUIET = '#142e3c','#476678'
WATER,RUST,GREEN = '#075f9a','#ac4217','#046952'
SOFT,GRAY,TINT = '#d4e0e5','#96adb8','#edf4f7'
WHITE = '#ffffff'
FONT = "system-ui, 'PingFang SC', 'Noto Sans CJK SC', 'Microsoft YaHei', sans-serif"


def rows(name):
    with (ROOT/(name+'.csv')).open(encoding='utf-8') as stream:
        return list(DictReader(stream))


class Canvas:
    def __init__(self,title,desc,h):
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{h}" '
                    f'viewBox="0 0 1100 {h}" role="img">',
                    f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>']
        self.rect(0,0,1100,h,'#f3f7f8')
        self.text(32,48,title,29,INK,'start',700)

    def rect(self,x,y,w,h,fill,r=0):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def text(self,x,y,s,size=17,color=INK,align='middle',weight=450):
        self.out.append(f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{color}" '
                        f'font-family="{FONT}" font-weight="{weight}" font-size="{size}">'
                        f'{escape(str(s))}</text>')

    def line(self,x,y,u,v,color=GRAY,width=3,dash=False):
        style = ' stroke-dasharray="5 6"' if dash else ''
        self.out.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" '
                        f'stroke-width="{width}" stroke-linecap="round"{style}/>')

    def dot(self,x,y,r,color,outline=WHITE,width=2):
        self.out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" '
                        f'stroke="{outline}" stroke-width="{width}"/>')

    def arrow(self,a,b,color,r=23):
        x,y = a
        u,v = b
        d = hypot(u-x,v-y)
        i,j = (u-x)/d,(v-y)/d
        u,v = u-i*(r+5),v-j*(r+5)
        a,b = u-14*i,v-14*j
        self.line(x+i*(r+5),y+j*(r+5),a,b,color,5)
        self.out.append(f'<path d="M{u:.2f} {v:.2f} L{a+8*j:.2f} {b-8*i:.2f} '
                        f'L{a-8*j:.2f} {b+8*i:.2f} Z" fill="{color}"/>')

    def vertex(self,x,y,num,paint=INK,r=23):
        self.dot(x,y,r,paint)
        self.text(x,y+7,num,20,WHITE,'middle',650)

    def done(self):
        return '\n'.join(self.out+['</svg>',''])


def origin():
    data = rows('flows')
    paths = {tag:[z for z in data if z['kind']=='first_strong' and z['branch']==tag]
             for tag in 'FIGOH'}
    title = '首运的阻力，让不共端点的远口提前一拍运水'
    c = Canvas(title,'甲架上水从板 4 经板 2 和 5 到达板 0。首运时免去阻力会令板 0 晚一拍收到水。',576)
    c.text(33,81,'甲架 001010111    ·    板 2 释放，板 4 蓄水    ·    只标出通往板 0 的三次关键输送',18,QUIET,'start')
    c.rect(24,105,458,402,WHITE,15)
    c.rect(498,105,578,402,WHITE,15)
    c.text(49,143,'首运口 24 与远口 05',21,INK,'start',650)
    nodes = {0:(399,427),1:(100,427),2:(250,294),3:(250,194),4:(100,294),5:(399,294)}
    for i,j in [(0,5),(1,4),(2,3),(2,4),(2,5)]:
        c.line(*nodes[i],*nodes[j],SOFT,4)
    for t,(i,j,x,y,color) in enumerate([(4,2,176,243,RUST),(2,5,325,243,WATER),(5,0,339,355,GREEN)],1):
        z = paths['F'][t]
        q = Q(int(z['p'+str(i)])-int(z['p'+str(j)]),4**(t+1))
        c.arrow(nodes[i],nodes[j],color)
        c.text(x,y,f'第 {t} 拍',16,color)
        c.text(x,y+25,q,19,color,'middle',650)
    for num,(x,y) in nodes.items():
        c.vertex(x,y,num,{0:GREEN,2:RUST,4:RUST,5:WATER}.get(num,QUIET))
    c.text(100,483,'另一支',16,QUIET)
    c.text(399,483,'第 4 拍首次收到',16,GREEN)
    c.text(525,143,'板 0 的首次到水时间',21,INK,'start',650)
    for t in range(3,6):
        x = 765+(t-3)*120
        c.text(x,184,f'第 {t} 拍',17,QUIET)
        c.line(x,200,x,431,SOFT,1.5,True)
    for n,(tag,label) in enumerate(zip('FIGOH',['自然输送','仅留首运阻力','首运免阻','首运空过','一直无阻'])):
        h = paths[tag]
        when = next((int(v['t']) for v in h if v['locked'][2]=='1'),-1)
        wet = next((int(v['t']) for v in h if int(v['p0'])), -1)
        y = 218+n*50
        c.text(526,y+6,tag,17,QUIET,'start',650)
        c.text(558,y+6,label,17,INK,'start')
        if when<0:
            assert wet<0
            c.text(885,y+6,'到第 24 拍仍空',17,QUIET)
        else:
            assert wet==when+1 and h[when]['flow'][2]=='1'
            x = 765+(when-3)*120
            c.line(x,y,x+120,y,SOFT,4)
            c.dot(x,y,8,WHITE,WATER,4)
            c.dot(x+120,y,10,GREEN)
    c.dot(583,472,7,WHITE,WATER,3)
    c.text(601,478,'05 锁上并运水',16,QUIET,'start')
    c.dot(794,472,9,GREEN)
    c.text(811,478,'板 0 首次收到水',16,QUIET,'start')
    c.text(32,549,'各分支从同一状态出发。G 只免去首运当拍的阻力，下一拍起就恢复自然规则。',18,QUIET,'start')
    return c.done()

def mirror():
    traces = rows('mirror')
    c = Canvas('六根真弹簧完全相同，空接头的排列改变了水流方向',
               '改变三个空口的排列，34 分别从 4 流向 3、从 3 流向 4 或保持未决。',635)
    c.text(33,81,'板 2 同时释放和蓄水。图中仅画真弹簧，箭头标出三条水路的首次输送。',18,QUIET,'start')
    for n,(code,sockets) in enumerate([('111001010001111','01、03、45'),
                                       ('010111110001110','04、05、13'),
                                       ('011101011001110','03、04、15')]):
        h = [z for z in traces if z['arm']=='now' and z['frame']==code]
        def timing(edge):
            return next((int(v['t']) for v in h if v['flow'+edge]=='1'),-1)
        center = 193+n*357
        c.rect(center-169,105,338,459,WHITE,15)
        c.text(center,143,'空口  '+sockets,20,INK,'middle',650)
        pos = {0:(center,189),2:(center,253),1:(center-95,305),
               5:(center+95,305),4:(center-95,418),3:(center+95,418)}
        for i,j in [(0,2),(1,2),(2,5),(1,4),(3,5),(3,4)]:
            c.line(*pos[i],*pos[j],SOFT,4)
        for i,j in [(1,4),(5,3)]:
            when = timing('14' if i==1 else '35')
            color = RUST if when==2 else WATER
            c.arrow(pos[i],pos[j],color,19)
            c.text(pos[i][0]+(43 if i==1 else -43),365,'第 '+str(when)+' 拍',16,color)
        time = timing('34')
        if time>=0:
            flow = Q(h[time]['dp43'])/4
            u,v = (4,3) if flow>0 else (3,4)
            c.arrow(pos[u],pos[v],GREEN,19)
            msg = f'第 {time} 拍    {u} → {v}    {abs(flow)}'
        else:
            msg = '34 保持未决'
            c.text(center,411,'同步',16,QUIET)
        for i,xy in pos.items():
            c.vertex(*xy,i,INK if i!=2 else RUST,19)
        c.text(center,484,msg,20,GREEN if time>=0 else QUIET,'middle',650)
        c.text(center,529,f"第 3 拍    x₄ − x₃ = {h[3]['dx43'].replace('-', '−')}",17,QUIET)
    c.text(32,605,'前两架的被动相容图相同。第三架多了 15 这个可能性，相容图从两幅增至四幅。',18,QUIET,'start')
    return c.done()


def figures():
    return {'origin.svg':origin(),'mirror.svg':mirror()}


if __name__=='__main__':
    for name,svg in figures().items():
        (ROOT/name).write_text(svg,encoding='utf-8')
