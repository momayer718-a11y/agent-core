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


def correction(h=None):
    h=pages.replay(2) if h is None else h
    a,b=h['06-28-S'],h['06-28-B']
    x,y=a['answer'],b['answer']
    require(a['view']==b['view'] and a['case']['incident']==b['case']['incident']==0 and
            a['case']['model']==b['case']['model'] and not a['tests'] and b['tests']==[x,y],'wrong pair')
    require([x['expr'],y['expr']]==['u'*10,'u'*11] and [x['score'],y['score']]==[16,256]
            and [x['parts'],y['parts']]==[[872],[871]],'wrong actions')
    v=a['view']
    peak=max(v['dust'])
    high=[t for t in v['sight'] if v['dust'][t]==peak]
    physical=w.steps(28,2)
    def effect(t):
        return w.transmit(28,physical[t],'S')
    outputs=[effect(t) for t in high]
    require(outputs==[2,2,5,5,4,4] and effect(872)==1 and high[0]==871,'wrong signals')
    require(w.consequence(a)=={'S':1} and w.consequence(b)=={'B':0},'wrong route')
    largest=max(v['dust'][t] for t in w.ALL if effect(t)==1)
    require(largest==128,'wrong cost')
    fig=Chart(562,'同一张题面，错误反而造出了条件 1',
              '两人都收到 0。S 用十个 u 得 16 粒，发出 1。B 试过同一动作又多走一步。'
              '把它的满分动作按 S 重算只能发出 2。S 的六个满分动作都不能发出 1。')
    fig.text(40,43,'AGENT CORE    /    余光     28',16,green,650)
    fig.text(40,93,'多退一步拿到满分，却失去了再造条件 1 的机会',34,ink,700)
    fig.text(40,132,'两位访客看到相同的世界。这里把两种行动都放回打乱关系的 S，比较它们的后果。',20,mid)
    for sx,v in [(62,'往回走'),(277,'停在'),(458,'收获'),(665,'按 S 传递'),(906,'证据')]:
        fig.text(sx,190,v,18,mid,550)
    for start,count,act,color,background,note in [
            (208,10,x,green,'#dceee6','S 实际行动'),(308,11,y,ink,'#ffffff','替换动作')]:
        t=act['parts'][0]
        fig.box(40,start,1040,86,background)
        for xx,label in [(62,str(count)+' 步'),(277,t),(458,str(act['score'])+' 粒'),(730,effect(t))]:
            fig.text(xx,start+55,label,32,color,680)
        fig.line(f'M609 {start+43} H657 M647 {start+33} L657 {start+43} L647 {start+53}',color)
        fig.text(906,start+52,note,21,color,560)
    fig.text(44,449,'六个满分动作依次给出',21,mid,540)
    for i,val in enumerate(outputs):
        xx=305+55*i
        fig.box(xx,416,44,46,'#ffffff',8)
        fig.text(xx+22,448,val,24,ink,650,'middle')
    fig.text(680,448,'没有一个能造出条件 1。',23,warm,640)
    fig.line('M41 485 H1079','#d0d8ce')
    fig.text(44,526,'对照 B 试过 10 步，最后选了 11 步。B 的实际传递被截断，输出为 0。',20,mid)
    return fig.render()
