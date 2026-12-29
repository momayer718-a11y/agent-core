"""Static contact diagrams from two registered rows and a labeled illustration."""
from csv import DictReader
from itertools import groupby
from pathlib import Path
from xml.sax.saxutils import escape

from clamp import save
from offsets import run
from wheel import drive

INK, FAINT, LINE = '#143544', '#47606a', '#d3ddd9'
TEAL, PALE, RUST, SAND = '#096f62', '#deefe9', '#a33e17', '#fbe4d4'
BG, WHITE = '#fcfbf7', '#ffffff'
COLS = 15


def cx(t):
    return 261 + t*61


class Plot:
    def __init__(self, headline, description, height):
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}">',
            f'<title>{escape(headline)}</title><desc>{escape(description)}</desc>',
            '<g font-family="sans-serif" fill="#143544">'
        ]
        self.box(0,0,1200,height,BG)
        self.box(48,38,6,40,TEAL)
        self.text(71,71,headline,36,INK,700)
        self.text(48,117,description,22)
        self.line(48,143,1152,143,LINE)
        self.text(48,179,'拍数',20,FAINT)
        for t in range(COLS):
            self.text(cx(t),179,t,20,FAINT,500,'middle')

    def box(self,x,y,w,h,color,rad=0):
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rad}" fill="{color}"/>')

    def text(self,x,y,words,size=21,color=INK,weight=400,anchor='start'):
        self.items.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                          f'font-weight="{weight}" fill="{color}">{escape(str(words))}</text>')

    def line(self,x,y,u,v,color=LINE,stroke=1.5):
        self.items.append(f'<path d="M{x} {y} L{u} {v}" fill="none" stroke="{color}" '
                          f'stroke-width="{stroke}" stroke-linecap="round"/>')

    def signals(self,y,label,values,hot=(),cool=()):
        self.text(48,y+7,label)
        for t,z in enumerate(values[:COLS]):
            x = cx(t)
            bg,fg = (SAND,RUST) if t in hot else ((PALE,TEAL) if t in cool else ('#eff2f1',INK))
            self.box(x-27,y-19,54,38,bg,5)
            self.line(x-9,y,x+9,y,fg,3)
            if z > 0:
                self.line(x,y-9,x,y+9,fg,3)

    def bands(self,y,label,values,names,colors):
        self.text(48,y+7,label)
        i = 0
        for name, seq in groupby(values[:COLS]):
            width = len(list(seq))
            bg,fg = colors[name]
            self.box(cx(i)-27,y-20,61*width-7,40,bg,6)
            self.text(cx(i)+(width-1)*30.5,y+7,names[name],21,fg,600,'middle')
            i += width

    def note(self,y,tag,content):
        self.text(48,y,tag,21,TEAL,700)
        self.text(228,y,content,21)

    def output(self):
        return ('\n'.join([*self.items,'</g></svg>'])+'\n').encode('utf8')


def grip():
    trace = []
    data, slips = run(0,2,0,0,3,5,trace=trace)
    assert data == (1,2,1,9,0) and slips == (2,5,6,7,8)
    with Path('phase0.csv').open() as file:
        sample = next(r for r in DictReader(file) if tuple(int(r[f]) for f in ('j','a','b','d','z')) == (2,0,0,3,5))
        assert tuple(int(sample[f]) for f in ('s','port','length','entry','wait')) == data
    t, torque, near, true, i, k, own, other, hold = zip(*trace)
    live = [drive(h-3) if h<3 else torque[h-3] for h in t]
    fig = Plot('转矩只改一拍，夹子滑动五次，长出一节链',
               '位置 2 的轮晚 3 拍受力，初角多 5 格。正负号表示方向，橙色标出翻面或失去合力。',838)
    fig.signals(221,'近轮转矩',torque,[1])
    fig.signals(268,'位置 2 的转矩',live,[4])
    for pos in range(3):
        y = 332 + pos*51
        fig.line(cx(0)-27,y,cx(14)+27,y,LINE,2)
        fig.text(48,y+7,('位置 0','位置 1','位置 2 · 受力轮')[pos],21,TEAL if pos==2 else INK)
    for h in range(COLS-1):
        fig.line(cx(h),332+i[h]*51,cx(h+1),332+i[h+1]*51,TEAL if hold[h] else RUST,4)
    for h in range(COLS):
        x,y = cx(h),332+i[h]*51
        fig.box(x-13,y-13,26,26,TEAL if hold[h] else RUST,13)
        if not hold[h]:
            fig.line(x-5,y-5,x+5,y+5,WHITE,2.6)
            fig.line(x-5,y+5,x+5,y-5,WHITE,2.6)
    fig.signals(498,'链头行程',own,slips,range(9,15))
    fig.signals(545,'夹到的行程',other,slips,range(9,15))
    fig.bands(604,'链长',k,['0 节','1 节'],[('#ebeeed',FAINT),(PALE,TEAL)])
    fig.line(48,652,1152,652)
    fig.note(696,'第 0 至 1 拍','夹在位置 0 时第一次合力，翻转下一拍的转矩。以后转矩照常交替。')
    fig.note(742,'第 6 至 7 拍','第一次碰到受力轮时两边方向相反，夹子滑过接缝，牵出一节链。')
    fig.note(788,'从第 9 拍起','回到位置 2，靠每拍合力留下。一节链足以同步，真实传力仍要三拍。')
    return fig.output()


def pair():
    with Path('pair.csv').open() as f:
        records = [{k:int(v) for k,v in r.items()} for r in DictReader(f)]
    a,b = [[r for r in records if r['d']==d] for d in (0,2)]
    assert len(a)==len(b)==22
    assert all(l[k]==r[k] for l,r in zip(a,b) for k in l if k not in ('d','z','true_output'))
    different = [l['t'] for l,r in zip(a,b) if l['true_output'] != r['true_output']]
    assert different == [0,1]
    fig = Plot('相差两拍，留下同一份接触记录',
               '受扰动的轮都在位置 2。甲直接受力，乙晚 2 拍受力且初角多 5 格。两局都在第 1 拍改变近轮转矩。',810)
    for j,(rows,name) in enumerate(((a,'甲'),(b,'乙'))):
        d = rows[0]['d']
        acted = [drive(t-d) if t < d else rows[t-d]['torque'] for t in range(COLS)]
        fig.signals(221+47*j,name+' · 受力轮转矩',acted,[1+d])
        fig.signals(334+47*j,name+' · 受力轮行程',[r['true_output'] for r in rows],different,range(6,15))
    fig.line(48,424,1152,424)
    fig.bands(469,'两局所碰位置',[r['i'] for r in a],['位置 0','位置 1','位置 2 · 受力轮'],
              [('#ebeeed',FAINT),('#e4eaf2',INK),(PALE,TEAL)])
    fig.signals(523,'两局链头行程',[r['left'] for r in a],[2,5],range(6,15))
    fig.signals(570,'两局接触行程',[r['right'] for r in a],[2,5],range(6,15))
    fig.line(48,616,1152,616)
    fig.note(660,'第 0 至 1 拍','两只受力轮的行程相反。此时夹子还在位置 0，碰不到这个差别。')
    fig.note(706,'第 2 和 5 拍','两边方向相反，两局的夹子都在这两拍滑向下一处。')
    fig.note(752,'第 6 拍以后','第一次碰到受力轮时，两局的轮已经同步。夹子此后都留在位置 2，链长为零。')
    return fig.output()


def build():
    return {'grip.svg':grip(),'pair.svg':pair()}


if __name__ == '__main__':
    save(build())
