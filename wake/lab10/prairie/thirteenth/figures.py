"""Three static illustrations drawn from the recorded tables."""
from csv import DictReader
from fractions import Fraction as Q
from pathlib import Path
from xml.sax.saxutils import escape
from hoist import save

PAPER = '#fcfbf6'
INK = '#183349'
GRAY = '#4a6072'
TEAL = '#08695f'
MINT = '#d9eee6'
PINE = '#1e877b'
PALE = '#e8edf1'
RUST = '#a8461b'
SAND = '#f9e1ca'
LINE = '#cad6d5'


def data(name):
    with Path(name+'.csv').open() as file:
        yield from DictReader(file)


class Chart:
    def __init__(self,title,note,height):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}">',
            f'<title>{escape(title)}</title><desc>{escape(note)}</desc>',
            '<g font-family="sans-serif">'
        ]
        self.box(0,0,1200,height,PAPER)
        self.box(44,35,7,39,TEAL)
        self.text(72,68,title,36,INK,700)
        self.text(44,113,note,22,GRAY)
        self.line(44,142,1156,142)

    def text(self,x,y,word,size=21,color=INK,weight=400,align='start'):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                          f'font-weight="{weight}" text-anchor="{align}">{escape(str(word))}</text>')

    def mid(self,x,y,word,size=21,color=INK,weight=500):
        self.text(x,y,word,size,color,weight,'middle')

    def box(self,x,y,w,h,fill,r=0):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def line(self,x,y,a,b,color=LINE,w=1.5):
        self.parts.append(f'<path d="M{x} {y} L{a} {b}" fill="none" stroke="{color}" '
                          f'stroke-width="{w}" stroke-linecap="round"/>')

    def dot(self,x,y,r,fill):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    def note(self,y,label,detail):
        self.text(44,y,label,22,TEAL,700)
        self.text(249,y,detail)

    def finish(self):
        return ('\n'.join([*self.parts,'</g></svg>'])+'\n').encode('utf8')


def power():
    case = next(row for row in data('first_cargo')
                if [row[x] for x in ('m','j','b','C','W','H','g','q4')]==list('21112100'))
    assert [case[f] for f in ('steps','end','time','raised','remote_work','base_loss')] == list('119279')
    fig = Chart('近端吊起一件货，远处的接头为什么会换位',
                '两根轴的动力源各供一单位功率。远端吊货左右各用一份力矩，滑套原先接在另一根轴上。',800)
    for p,(name,loads,left,right,blurb) in enumerate([
        ('空转收绳',((1,1,0),(1,1,0)),'1/2','1/2','左右同速，差动端不动'),
        ('近端吊货',((1,1,2),(1,1,0)),'1/4','1/2','右边多走一格，推动滑套'),
        ('货到顶、换接后',((1,2,0),(1,0,0)),'1/3','1/3','两边都取甲轴，滑套不再换位')
    ]):
        start = 44+379*p
        fig.text(start,200,f'{p+1}   {name}',25,INK,700)
        for k,(base,far,near) in enumerate(loads):
            y = 253+k*75
            fig.text(start,y+8,('甲轴','乙轴')[k],20,GRAY)
            step = start+60
            for amount,color in [(base,GRAY),(far,TEAL),(near,RUST)]:
                if amount:
                    fig.box(step,y-19,66*amount-3,38,color,5)
                    fig.mid(step+33*amount-1,y+8,amount,22,PAPER,700)
                    step += 66*amount
        fig.box(start,388,352,127,PALE,9)
        fig.text(start+15,422,'左右两端的转速',19,GRAY)
        fig.mid(start+93,464,left,31,INK,700)
        fig.mid(start+259,464,right,31,INK,700)
        fig.mid(start+93,496,'左 · 甲轴',18,GRAY)
        fig.mid(start+259,496,('右 · 乙轴' if p<2 else '右 · 甲轴'),18,GRAY)
        fig.mid(start+176,561,blurb,21,TEAL if p==2 else INK,600)
    for x,color,label in [(44,GRAY,'基础阻力矩'),(254,TEAL,'远端吊货力矩'),(508,RUST,'近端吊货力矩')]:
        fig.box(x,602,22,22,color,4)
        fig.text(x+32,621,label,19,GRAY)
    fig.line(44,655,1156,655)
    fig.note(702,'差速从哪里来','近端重量为 2，提升 1 格用了 4 个时间单位。同期甲轴转 1 格，乙轴转 2 格。')
    fig.note(754,'整段功账','两轴共供 18。近端提货用 2，远端提货用 7，基础阻力耗去 9。')
    return fig.finish()


def relay():
    lines = [r for r in data('ring_trace') if r['arm']=='moving']
    times = {}
    for row in lines:
        t = Q(row['start'])+Q(row['dt'])
        for i in row['turned'].split():
            times[int(i)] = t
    off = max(Q(r['start'])+Q(r['dt']) for r in lines if r['phase']=='raise')
    on = min(Q(r['start']) for r in lines if r['phase']=='raise')
    assert list(times)==[0,7,1,6,2,5,3,4] and off==Q(356,27)
    assert max(times.values())-min(times.values())==Q(105,2)
    fig = Chart('近端卸货后，另外六台才陆续换接',
                '八台都在吊货。橙色时段为近端提货期。圆点是换接时刻，绿色条表示此后两端使用同一根轴。',838)
    x = lambda t: round(218+float(t)*13.6,3)
    fig.box(x(on),196,x(off)-x(on),447,SAND)
    for t in range(0,61,10):
        fig.line(x(t),198,x(t),646,LINE)
        fig.mid(x(t),679,t,19,GRAY)
    fig.text(44,178,'卷扬机',20,GRAY)
    fig.mid(x(on),178,'开始',19,RUST,650)
    fig.mid(x(off),178,'卸货',19,RUST,650)
    fig.line(x(on),196,x(on),645,RUST,1.5)
    fig.line(x(off),196,x(off),645,RUST,1.5)
    fig.text(1146,679,'时间',19,GRAY,500,'end')
    for i in range(8):
        y = 221+i*57
        t = times[i]
        fig.text(44,y+7,f'{i} 号',22,INK,650)
        fig.text(108,y+7,f'原取 {(i+1)%8}',18,GRAY)
        fig.line(x(0),y,x(t),y,GRAY,2)
        fig.box(x(t),y-12,x(67)-x(t),24,MINT,3)
        fig.dot(x(t),y,10,TEAL)
        if t>61:
            fig.text(x(t)-19,y-9,f'{float(t):.2f}',19,TEAL,700,'end')
        else:
            fig.text(x(t)+18,y+7,f'{float(t):.2f}',19,TEAL,700)
    fig.line(44,703,1156,703)
    fig.note(748,'负担随滑套转移','0 和 7 号先换。其余依次为 1、6、2、5、3、4 号。最后一台在约 64.20 时换接。')
    fig.note(795,'货仍由原轴承担','同样提起近端货物，0 和 7 号的滑套也先换。剩下六只滑套始终没有跨齿。')
    return fig.finish()


def shelves():
    records = list(data('delivery'))
    runs = [[r for r in records if r['arm']=='separate' and int(r['example'])==idx] for idx in (0,1)]
    landed = next(row for row in runs[0] if row['land']=='1 2')
    assert landed['ports']=='0231' and landed['heights'].split()[1:]==['10','10','19/2']
    assert runs[0][-1]['next']=='0123' and runs[1][-1]['next']=='0321'
    fig = Chart('相差半格的货，打破了已经恢复的同步',
                '1、2 号先把货送上架。3 号曾经慢了半格，同速以后一直落在后面。此时近端早已卸货。',897)
    fig.text(44,187,'第一次上架时',24,INK,700)
    for j in (1,2,3):
        x = 125+168*(j-1)
        drop = 0 if j<3 else 55
        color = TEAL if j<3 else RUST
        fig.line(x,226,x,316+drop,GRAY,3)
        fig.dot(x,227,15,GRAY)
        fig.dot(x,227,7,PAPER)
        fig.box(x-43,277+drop,86,49,color,5)
        fig.mid(x,309+drop,f'{j} 号',21,PAPER,650)
        fig.line(x-64,328,x+64,328,color if j!=3 else LINE,4)
        fig.mid(x,414,('10 格' if j<3 else '9.5 格'),21,color,600)
    fig.text(598,227,'两件货被托住，2 号轴先减负',25,INK,650)
    fig.text(598,273,'1 和 2 号都在用 2 号轴，它一下少担两份。',21)
    fig.text(598,311,'3 号到架之前，两只滑套已经走满一齿。',21)
    fig.text(598,367,'一直重载或四件同时托住，旧错接都不动。',21,TEAL,600)
    fig.line(44,451,1156,451)
    for k,(heading,route,detail) in enumerate([
        ('先停在错接上',landed['ports'],'1、2、3 号各取别人的轴'),
        ('甲 · 最后全部换对',runs[0][-1]['next'],'每台的两端都由自己的轴带动'),
        ('乙 · 最后仍有两台接错',runs[1][-1]['next'],'1 和 3 号互取，差速又消失')
    ]):
        center = 217+k*380
        fig.mid(center,511,heading,23,INK,650)
        for j,target in enumerate(map(int,route)):
            color = TEAL if j==target else RUST
            x = center-90+j*60
            dest = center-90+target*60
            fig.line(x,576,dest,699,PAPER,11)
            fig.line(x,576,dest,699,color,4)
        for j,target in enumerate(map(int,route)):
            x = center-90+j*60
            fig.dot(x,576,20,INK)
            fig.mid(x,583,j,20,PAPER,600)
            fig.box(x-20,679,40,40,PALE,5)
            fig.mid(x,706,j,20,INK,600)
        fig.text(center-159,583,'台',18,GRAY)
        fig.text(center-159,707,'轴',18,GRAY)
        fig.mid(center,766,detail,19,GRAY)
    fig.line(44,802,1156,802)
    fig.text(44,851,'连线表示每台右端取哪根轴，左端始终取本轴。甲与乙只改了 1 号台插口的排列次序。',21,INK)
    return fig.finish()


def build():
    return {'power.svg':power(),'relay.svg':relay(),'shelves.svg':shelves()}


if __name__ == '__main__':
    save(build())
