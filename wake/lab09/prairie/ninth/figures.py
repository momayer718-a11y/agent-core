"""Diagrams assembled from the published examples and decision tree."""
from math import hypot
import json
from audit import read
from probes import counters,step
from returns import language,slope
from timing import spatial

INK = '#102f41'
TEAL = '#006c67'
RUST = '#a03e1c'
MUTED = '#465e71'
LIGHT = '#edf2f5'


class Pic:
    def __init__(self,height,title):
        self.s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="{height}" viewBox="0 0 1040 {height}" role="img">',
                  f'<title>{title}</title>',f'<rect width="1040" height="{height}" fill="#fafbfc"/>',
                  '<g font-family="sans-serif" text-anchor="middle">']

    def text(self,x,y,v,size=21,color=INK,bold=False):
        weight = 'bold' if bold else 'normal'
        self.s.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{v}</text>')

    def box(self,x,y,w,h,fill=LIGHT):
        self.s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}"/>')

    def arrow(self,a,b,color,shift=7):
        dx,dy = b[0]-a[0],b[1]-a[1]
        L = hypot(dx,dy)
        u,v = dx/L,dy/L
        def point(x,y=0):
            return f'{a[0]+u*x-v*(y+shift):.2f},{a[1]+v*x+u*(y+shift):.2f}'
        self.s.append(f'<path d="M{point(30)} L{point(L-38)}" fill="none" stroke="{color}" stroke-width="3"/>')
        self.s.append(f'<polygon points="{point(L-30)} {point(L-42,6)} {point(L-42,-6)}" fill="{color}"/>')

    def finish(self):
        return '\n'.join(self.s+['</g>','</svg>',''])


def houses():
    p = Pic(395,'五间屋子的两种接法。挡板为 0 走绿色，为 1 走橙色。')
    p.text(520,36,'每次先沿挡板指出的路离开，再把挡板翻面',24,INK,True)
    for d,y in enumerate((104,300)):
        p.text(68,y+8,('直线','旁置入口')[d],23,INK,True)
        places = [(256+118*i,y-(94 if i==2 and d else 0)) for i in range(5)]+[(165,y),(819,y)]
        for i,row in enumerate(spatial(5,d)):
            for j,v in enumerate(row):
                p.arrow(places[i],places[v],(TEAL,RUST)[j],7 if v<5 and not (d and i==2) else 0)
        for i,(x,z) in enumerate(places):
            if i<5:
                col = INK if i==2 else '#e3eaf0'
                p.s.append(f'<circle cx="{x}" cy="{z}" r="26" fill="{col}"/>')
                p.text(x,z+8,i+1,23,'#ffffff' if i==2 else INK,True)
            else:
                p.box(x-29,z-23,58,46,(TEAL,RUST)[i-5])
                p.text(x,z+7,str(i-5)+' 门',18,'#ffffff',True)
        p.text(928,y+6,('能重访 3','3 只走一次')[d],18,MUTED)
    p.text(323,372,'0 路向左',21,TEAL,True)
    p.text(520,372,'从 3 号开始',21,INK,True)
    p.text(717,372,'1 路向右',21,RUST,True)
    return p.finish()


def six_rows():
    tree = json.loads(next(r[-1] for r in read('exact.csv') if r[:2]==['5','1']))
    paths = {}
    for d in (0,1):
        for initial in counters(5,d):
            x = initial
            node = tree
            route,answers = [],[]
            while node:
                j = node[0]
                y,x = step(5,d,x,j)
                route.append(j)
                answers.append(y)
                node = node[y+1]
            assert len(route)==6
            key = tuple(answers[:3])
            pair = paths.setdefault(key,[None,None])
            item = (route,answers[3:])
            assert pair[d] is None or pair[d]==item
            pair[d] = item
    assert len(paths)==6
    for key,((a,l),(b,r)) in sorted(paths.items()):
        assert a==b and l[:2]==r[:2] and l[-1]!=r[-1]
        assert a[:3]==[3,5 if key[0] else 1,5 if key[:2]==(1,1) else 1]
        yield key,a[3:],l[-1],r[-1]


def decision():
    p = Pic(458,'五间的六问方案，后面三次从哪间投珠由前三次回答决定')
    p.text(520,39,'先投 3。若出 0 门，接着投 1、1。若出 1 门，接着投 5。',23,INK,True)
    p.text(520,74,'前两次是 10 时第三次投 1，是 11 时第三次投 5。',21,MUTED)
    centers = (156,403,675,906)
    for x,v in zip(centers,('前三次门号','接着投哪三间','第六次出 0 门','第六次出 1 门')):
        p.text(x,124,v,21,INK,True)
    for i,(key,tail,l,r) in enumerate(six_rows()):
        y = 165+i*45
        if i%2==0:
            p.box(31,y-29,978,42)
        p.text(156,y,'  '.join(map(str,key)),22)
        p.text(403,y,'、'.join(map(str,tail)),22,INK,True)
        for j in (0,1):
            p.text(centers[2+j],y,'直线' if l==j else '旁置',21,TEAL if l==j else RUST,True)
    p.text(520,435,'第四和第五次照常投珠，无需读门号。表中包括全部可能的前三次记录。',19,MUTED)
    return p.finish()


def loops():
    p = Pic(416,'十三间，回流点决定第十一拍能否认出形状')
    for i,j in enumerate((5,9)):
        y = 42+188*i
        p.text(520,y,f'出 0 门接回 6 号，出 1 门接回 {j} 号',23,INK,True)
        a,b = [slope(13,6,j,d) for d in range(2)]
        if i==0:
            common = language(a,10)&language(b,10)
            assert len(common)==1 and not language(a,11)&language(b,11)
            w = min(common)
            pair = [2*w,2*w+1]
        else:
            assert a==b
            pair = [min(language(a,11))]*2
        for d,(rate,record) in enumerate(zip((a,b),pair)):
            assert record in language(rate,11)
            z = y+50+49*d
            p.text(72,z+7,('直线','旁置')[d],21,INK,True)
            for col,v in enumerate(format(record,'011b')):
                diff = not i and col==10
                p.box(138+60*col,z-20,48,40,(TEAL if d==0 else RUST) if diff else '#e3eaf0')
                p.text(162+60*col,z+8,v,22,'white' if diff else INK,True)
            p.text(910,z+7,'周期内 1 占 '+str(rate),20,MUTED)
    p.text(520,395,'上面两行前十拍相同，下一拍分开。下面两行可以同相位一直走下去。',19,MUTED)
    return p.finish()


if __name__=='__main__':
    import sys
    sys.stdout.write((houses,decision,loops)[int(sys.argv[1])]())
