"""Vector diagrams from the public logs. All text remains searchable."""
from html import escape
from xml.etree import ElementTree
from . import world as w,metrics as m,trajectory as tr,surface
from .surface import require

INK='#142D35'
MID='#48616A'
FAINT='#C7D6D4'
PAPER='#F9F9F4'
SEA='#006C61'
BLUE='#315D9C'
RUST='#A94523'
PALE='#DDF1E9'
FONT='PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif'
NUM='SFMono-Regular, Consolas, Liberation Mono, monospace'


class Figure:
    def __init__(self,width,height,title,desc):
        self.width=width
        self.height=height
        self.parts=[f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" '
                    f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                    '<title id="title">'+escape(title)+'</title>',
                    '<desc id="desc">'+escape(desc)+'</desc>']
        self.rect(0,0,width,height,PAPER)

    def rect(self,x,y,width,height,fill,radius=0,border='none'):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                          f'rx="{radius}" fill="{fill}" stroke="{border}"/>')

    def text(self,x,y,label,size=22,tone=INK,weight=400,anchor='start',num=False):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="{NUM if num else FONT}" '
                          f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
                          f'fill="{tone}">{escape(str(label))}</text>')

    def path(self,points,color=MID,width=2,dash='none'):
        self.parts.append(f'<path d="{points}" fill="none" stroke="{color}" stroke-width="{width}" '
                          f'stroke-linecap="round" stroke-dasharray="{dash}"/>')

    def line(self,x,y,a,b,*args):
        self.path(f'M {x} {y} L {a} {b}',*args)

    def dot(self,x,y,r,color):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def finish(self):
        doc='\n'.join(self.parts+['</svg>',''])
        ElementTree.fromstring(doc)
        return doc


def first_return(h):
    keys=[w.key(g,10,'F'+z) for g in (1,2) for z in 'XY']
    a,b,c,d=[m.observation(h[k]) for k in keys]
    require((a['start'],b['start'],a['out'],b['out'],c['out'],d['out'])==
            ('01','35',None,None,'01','15'),'changed transfer')
    v=h[keys[2]]['view']
    require(c['zone']==d['zone']=='01479' and c['model']==d['model'] and
            a['zone']==b['zone']=='03468' and c['code'] and d['effect']=='XY' and
            v==h[keys[3]]['view'] and v['input'] is None and not v['points'] and not v['fee'] and
            ''.join(surface.free(v))=='CDJK' and
            [h[k]['info']['end'] for k in keys]==['ABCDE NN','ABCDE NN','ABCDE CD','ABCDE CJ'] and
            w.row(10)['zones']['X']=='01458','changed example')
    f=Figure(1160,650,'线在无用时已经重现',
        '第十张图，两条历史第一代出口都为空。第二代看到同样的空入口，一位写回 01，'
        '另一位写了 15。两人实际都没选 01 线唯一支持的分组。')
    f.text(52,52,'第 10 图    /    免费组    /    前两代',20,SEA,600)
    f.text(1106,52,'四次访问均为 20 分',20,MID,400,'end')
    f.text(52,112,'线已经回来，工作还没需要它',43,INK,700)
    f.line(54,146,1106,146,FAINT,2)
    for x,title,subtitle in [(53,'起点','两种相反的分组'),(418,'第一代出口','两人都交了 NN'),(803,'第二代出口','两人都只看到空入口')]:
        f.text(x,193,title,26,INK,600)
        f.text(x,229,subtitle,21,MID)
    for y,e,z,color in [(294,'01','X',SEA),(438,'35','Y',BLUE)]:
        f.rect(53,y-36,103,72,color,12)
        f.text(104,y+13,e,38,'#FFFFFF',600,'middle',True)
        f.text(175,y+8,'指向 '+z,22,color,600)
        f.path(f'M 268 {y} C 345 {y} 343 366 413 366',color,4)
    f.rect(408,323,155,86,'#E3E9E8',15)
    f.text(485,378,'空',34,INK,600,'middle')
    f.text(484,452,'没有端点留下',20,MID,400,'middle')
    for y,out,pick,meaning,tone in [(294,'01','CD','原端点重现',SEA),(438,'15','CJ','兼容两种分组',MID)]:
        f.path(f'M 565 366 C 658 366 636 {y} 719 {y}',tone,3,'7 7')
        f.text(743,y+8,pick,25,tone,600,'middle',True)
        f.text(781,y+7,'→',25,tone,400,'middle')
        f.rect(803,y-36,103,72,PALE if tone==SEA else '#E3E9E8',12)
        f.text(854,y+13,out,38,tone,600,'middle',True)
        f.text(927,y+8,meaning,22,tone,600)
    f.line(53,504,1106,504,FAINT,2)
    f.text(53,552,'第二代可选端点为 CDJK。取排在最前的 CD，换回原编号正好是 01。',23,INK,500)
    f.text(53,598,'这条线唯一支持 01458。两人实际交的都是 01479。虚线表示从空入口重新选择。',22,MID)
    return f.finish()


def save(name,text):
    target=w.HERE/name
    if target.exists():
        require(target.read_text()==text,'changed diagram')
    else:
        with target.open('x') as f:
            f.write(text)


if __name__=='__main__':
    save('first-return.svg',first_return(tr.collect(2)))
