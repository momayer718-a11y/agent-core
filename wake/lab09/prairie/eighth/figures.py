"""Generate the two static diagrams from checked example paths."""
from audit_mirror import rates, change
from motion import exits

ink = '#142c42'
muted = '#486277'
teal = '#006e68'
rust = '#a83f1c'


class Diagram:
    def __init__(self,height,title):
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}" role="img">',
                      f'<title>{title}</title>', f'<rect width="1000" height="{height}" fill="#f8fafb"/>',
                      '<g font-family="sans-serif" text-anchor="middle">']

    def text(self,x,y,label,color=ink,size=22,bold=False):
        weight = 'bold' if bold else 'normal'
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{label}</text>')

    def box(self,x,y,w,h,color):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{color}"/>')

    def bits(self,x,y,word,step=47):
        for i,v in enumerate(word):
            pos = x+i*step
            fill = ink if v else 'white'
            self.parts.append(f'<circle cx="{pos}" cy="{y}" r="17" stroke="{ink}" stroke-width="1.5" fill="{fill}"/>')
            self.text(pos,y+7,v,'white' if v else ink,20,True)

    def finish(self):
        return '\n'.join(self.parts+['</g>','</svg>',''])


def chase():
    pic = Diagram(426,'六格单向移动的两张边图，前四次翻转格号一样，第五次分离')
    pic.text(220,41,'两道界',teal,25,True)
    pic.text(780,41,'四道界',rust,25,True)
    pic.text(500,41,'下一次翻哪格',muted,20)
    states = (3,15)
    moves = exits(6,142)
    for j,i in enumerate((0,5,1,0,None)):
        y = 86+64*j
        for x,v in zip((95,655),states):
            pic.bits(x,y,[(v>>b)&1 for b in range(6)],50)
        if i is not None:
            assert all(i in moves[v] for v in states)
            states = tuple(moves[v][i] for v in states)
            pic.box(458,y-20,84,40,'#e1e9f0')
            pic.text(500,y+8,i,ink,24,True)
        else:
            assert [list(moves[v]) for v in states]==[[4],[2]]
            pic.text(441,y+8,'只能 4',teal,22,True)
            pic.text(559,y+8,'只能 2',rust,22,True)
    pic.text(500,405,'每行从边 0 写到边 5，首尾相接。格 i 翻转会交换边 i−1 与边 i。',muted,19)
    return pic.finish()


def cycle():
    pic = Diagram(368,'十格环的一段循环，格 3 和格 5 的翻转概率交替升降')
    pic.text(272,40,'十条边的当前状态',ink,24,True)
    pic.text(607,40,'翻格 3',teal,22,True)
    pic.text(755,40,'翻格 5',rust,22,True)
    pic.text(901,40,'实际翻转',muted,20)
    w = initial = tuple(map(int,'1101010000'))
    for j,i in enumerate((3,5,3,5)):
        y = 91+64*j
        row = rates(w,1)
        assert row[i]==5 and row[8-i]==3 and sum(w)==4
        assert rates(tuple(1-x for x in w),1)[i]==3
        pic.box(130,y-24,97,48,'#b8e7dd')
        pic.box(230,y-24,97,48,'#fed5bf')
        pic.bits(54,y,w,50)
        for a,x,col in ((3,607,teal),(5,755,rust)):
            pic.text(x,y+8,f'{row[a]} / 160',col,23,a==i)
        pic.text(901,y+8,i,ink,24,True)
        w = change(w,i)
    assert w==initial
    pic.text(500,346,'第四步后回到首行。表中为每拍概率，只列出两个位置，其他位置也可能动。',muted,19)
    return pic.finish()


if __name__=='__main__':
    import sys
    sys.stdout.write((chase,cycle)[int(sys.argv[1])]())
