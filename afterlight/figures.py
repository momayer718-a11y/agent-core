"""Compact, GitHub-readable figures. Rendered from public measurements."""
from html import escape
from . import world as w,pages,equivalence
from .surface import require

ink,mid,green,warm,paper='#17362f','#42625d','#016457','#a83f10','#f5f3ed'


class Chart:
    def __init__(self,height,title,description):
        self.rows=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {height}" '
                   f'width="1120" height="{height}" role="img" aria-labelledby="heading description">',
                   '<title id="heading">'+escape(title)+'</title>',
                   '<desc id="description">'+escape(description)+'</desc>',
                   '<style>text{font-family:system-ui,"PingFang SC","Microsoft YaHei",sans-serif;'
                   'font-variant-numeric:tabular-nums}</style>']
        self.box(0,0,1120,height,paper,18)

    def text(self,x,y,value,size=20,color=ink,weight=450,anchor='start'):
        self.rows.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                         f'text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')

    def box(self,x,y,width,height,fill,r=12):
        self.rows.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{r}" fill="{fill}"/>')

    def line(self,d,color):
        self.rows.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>')

    def render(self):
        return '\n'.join([*self.rows,'</svg>'])+'\n'


def witness():
    h=pages.replay(1)
    r=h['02-09-D']
    real=w.action(r)
    alt=w.steps(9,2)[314]
    require(r['case']['incident']==6 and r['answer']['score']==64 and w.dose(alt,6)==512 and
            h['03-09-D']['case']['incident']==3,'unexpected witness')
    require([w.transmit(9,a,'D') for a in [real,alt]]==[3,3] and
            [w.transmit(9,a,'K') for a in [real,alt]]==[4,6],'different witness')
    v=equivalence.evidence(6,64,3)
    require(v['possible']==0 and v['permitted']==[2,8,32,128,512],'not diagnostic')
    fig=Chart(506,'一份失误比满分更能辨认世界',
              '在等机会打乱的世界，收到 6 时，390 得 64，314 得 512。两者都送出 3。'
              '若保留原来的关系，收到 6 还要送出 3，就不可能得 64。')
    fig.text(40,44,'AGENT CORE    /    余光     09',16,green,650)
    fig.text(40,94,'只看下一代，两种过去完全一样',34,ink,700)
    fig.text(40,132,'同一时钟，入射条件为 6。保持等机会打乱的规则 D，只换前代的落点。',20,mid)
    for y,label,t,score,paint in [(165,'实际发生',390,64,warm),(252,'替换动作',314,512,green)]:
        fig.box(40,y,570,72,'#ffffff')
        fig.text(64,y+44,label,20,paint,650)
        fig.text(224,y+44,f'停在 {t}',23,ink,550)
        fig.text(570,y+45,f'{score} 粒',28,paint,700,'end')
        fig.line(f'M610 {y+36} H650 Q667 {y+36} 680 {245+(y-208)//10} L709 245',paint)
    fig.line('M710 245 H775 M761 234 L776 245 L761 256',ink)
    fig.box(794,165,286,159,ink)
    fig.text(937,208,'下一代都收到',20,'#e6f3eb',500,'middle')
    fig.text(937,284,3,66,'white',700,'middle')
    fig.box(40,350,1040,124,'#e3ebe4')
    fig.text(65,393,'保留原关系 K，收到 6 又送出 3，只允许五种产量',21,ink,580)
    fig.text(65,443,'、'.join(map(str,v['permitted']))+' 粒',27,green,680)
    fig.text(1052,442,'这时 64 粒就足以排除 K',22,warm,650,'end')
    return fig.render()
