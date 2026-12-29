"""Print a static diagram of the verified 18-piece mechanism."""
from demo import GOOD,slots,witnesses
from html import escape


def draw():
    ink,muted,teal,gold = '#152F3C','#456071','#006C63','#B14A14'
    paper,light = '#F7F8F6','#DFE8EB'
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="980" viewBox="0 0 1440 980" role="img" aria-labelledby="title desc">',
           '<title id="title">固定工位在左倾与上倾后先后发挥不同作用</title>',
           '<desc id="desc">18 件料台有三格短轨和十五格长轨。左倾后工位接触两处短轨，上倾后接触一短一长。底部展示一个要等三十圈的装载。</desc>']
    def text(x,y,s,size=23,color=ink,bold=False,anchor='start'):
        font = 'system-ui, PingFang SC, Microsoft YaHei, sans-serif'
        weight = 680 if bold else 450
        doc.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-family="{font}" font-size="{size}" font-weight="{weight}">{escape(s)}</text>')
    def box(x,y,w,h,fill,r=0,stroke='none',thick=0):
        doc.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{thick}"/>')
    def center(x,y,s,size=22,color=ink,bold=False):
        text(x,y,s,size,color,bold,'middle')
    box(0,0,1440,980,paper)
    box(54,43,7,46,teal,2)
    text(80,80,'一处固定工位，先收拢，再跨轨交换',41,ink,True)
    text(80,125,'每次倾到底，只要框内两格都有件，就把较轻的留在上格。',24,muted)
    box(909,42,26,26,teal,5)
    text(948,64,'短轨 A',22,ink,True)
    box(1080,42,26,26,light,5)
    text(1119,64,'长轨 B',22,ink,True)
    box(1245,42,26,26,'none',5,gold,4)
    text(1285,64,'工位',22,ink,True)
    text(909,122,'数字追踪槽位，工位只交换料件。',22,muted)
    box(54,155,1332,1,'#CBD7D9')
    centers = [176,448,720,992,1264]
    titles = ['圈初','R   向右','D   向下','L   向左','U   向上']
    short = {9,11,12}
    phases = list(slots(GOOD))
    for j,(x,state) in enumerate(zip(centers,phases)):
        center(x,205,titles[j],25,ink,True)
        top,left,k = 233,x-92,46
        box(left-6,top-6,196,334,'#FFFFFF',10,'#BACBCF',2)
        for i in range(28):
            r,c = divmod(i,4)
            u,v = left+k*c,top+k*r
            label = state.get(i)
            color = '#F4F6F6' if label is None else teal if label in short else light
            box(u+3,v+3,40,40,color,6)
            if label is not None:
                center(u+23,v+31,str(label),22,'white' if label in short else ink,True)
        box(left+k,top+3*k,46,92,'none',8,gold,4)
        center(x,603,['圈初不比较','两格都空','只有下格有件','短轨内部收拢','两轨之间交换'][j],
               22,gold if j>=3 else muted,j>=3)
        if j<4:
            cx = x+136
            doc.append(f'<path d="M {cx-16} 392 h 30 m -10 -10 l 10 10 -10 10" fill="none" stroke="#849DA5" stroke-width="3" stroke-linecap="round"/>')
    text(59,660,'左倾后，框内较重的件被送到 11。上倾后，11 和长轨的 5 恰好同框。',25,ink,True)
    box(54,700,1332,236,'#E6EFEC',18)
    text(86,748,'为什么要等 30 圈',29,teal,True)
    text(366,747,'轻件起初在 2、11、14。目标是让它们都留在 9、11、12。',22,muted)
    _,two,_ = witnesses()
    for j,(t,note) in enumerate(((14,'换走一件重件'),(15,'下一件重件还没到，错过轻件'),(30,'轻件绕行一圈，终于分好'))):
        x = (86,476,962)[j]
        if j:
            box(x-28,782,2,121,'#BBD1C9')
        text(x,811,'第 '+str(t)+' 圈',24,teal,True)
        text(x,852,note,23,ink,True)
        text(x,894,'圈末轻件在 '+ '、'.join(map(str,two[t][1])),21,muted)
    doc.append('</svg>')
    return '\n'.join(doc)+'\n'


if __name__=='__main__':
    print(draw(),end='')
