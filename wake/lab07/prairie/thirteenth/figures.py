"""Static figures constructed from the finite trajectories."""
from html import escape
from rings import D, Press, group_list, readout
from wear import Tool, text, show

INK='#182d41'
MUTED='#4d6371'
SEA='#00786b'
RUST='#ad4119'
GRAY='#e2e9eb'
LIGHT='#f5f7f5'
PALE='#dcf1eb'
SAND='#fce8d9'
WHITE='#ffffff'
FONT="sans-serif"
MONO='monospace'
# Direction 0 is up. Position order and increasing angles are clockwise.
POINTS=((0,-1),(.7071,-.7071),(1,0),(.7071,.7071),(0,1),(-.7071,.7071),(-1,0),(-.7071,-.7071))
CODES=dict(group_list())


class Canvas:
    def __init__(self,w,h,title):
        self.data=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">',
                   '<title>'+escape(title)+'</title>']
        self.box(0,0,w,h,LIGHT)
        self.label(32,43,title,26,INK,700,'start')

    def close(self):
        return '\n'.join(self.data+['</svg>',''])

    def box(self,x,y,w,h,color,r=0):
        self.data.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def label(self,x,y,w,size=17,fill=INK,weight=400,anchor='middle',font=FONT):
        self.data.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{fill}" font-family="{font}" font-weight="{weight}">{escape(str(w))}</text>')

    def line(self,x,y,u,v,color,width=2):
        self.data.append(f'<path d="M{x:.2f} {y:.2f} L{u:.2f} {v:.2f}" stroke="{color}" stroke-width="{width}" stroke-linecap="round" fill="none"/>')

    def dot(self,x,y,r,fill):
        self.data.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}"/>')

    def arrow(self,x,y,j,d,col):
        a,b=POINTS[j]
        u,v=x+a*d,y+b*d
        self.line(x-a*d,y-b*d,u,v,col,2.4)
        for s in (-1,1):
            self.line(u,v,x+.38*a*d+s*.46*b*d,y+.38*b*d-s*.46*a*d,col,2.4)

    def circle(self,x,y,h,active):
        self.dot(x,y,72,GRAY)
        self.dot(x,y,69,WHITE)
        for k,(a,b) in enumerate(POINTS):
            u,v=x+a*70,y+b*70
            selected=str(k) in active
            self.dot(u,v,16,SEA if selected else GRAY)
            self.arrow(u,v,int(h[k]),9,WHITE if selected else MUTED)
            self.label(round(x+a*101),round(y+b*101)+5,k,14,MUTED,500,'middle',MONO)

    def row(self,x,y,h,span=40,col=SEA,highlight=()):
        for i,k in enumerate(h):
            u=x+i*span
            self.box(u-span//2+2,y-19,span-4,38,WHITE if k=='.' else
                     (PALE if col==SEA else SAND if col==RUST else GRAY),5)
            if k=='.':
                self.dot(u,y,4,MUTED)
            else:
                self.arrow(u,y,int(k),10,col)
            self.label(u,y+41,k,17,INK,600,'middle',MONO)
            if i in highlight:
                self.line(u-9,y+48,u+9,y+48,RUST,3)


def history(h,k=0):
    machine=Tool(CODES[7])
    path,roles,start=machine.run(h,4,k)
    machine.press.cache_clear()
    return [(text(board),text(load),show(group)) for (board,load),group in zip(path,roles)]


def handoff():
    pic=Canvas(1080,515,'从全体接触到奇偶轮换')
    pic.label(32,76,'每圈外的数字是位置。箭头从正上方起每格转 45°。深色位置负责压下一张盘。',18,MUTED,400,'start')
    values=history('05224750')
    assert values[2:]==[('01234567','43434343','1357'),('01234567','34343434','0246')]
    for j,((h,e,m),caption) in enumerate(zip(values,['净零','整圈，步长不齐','等步，奇数位接触','等步，偶数位接触'],strict=True)):
        x=147+262*j
        pic.box(x-121,101,242,358,WHITE,12)
        pic.label(x,132,f'第 {j} 代',19,INK,700)
        pic.circle(x,254,h,m)
        pic.label(x,260,'0' if j==0 else '+1',22,SEA if j else MUTED,700,'middle',MONO)
        pic.label(x,389,caption,17,INK,600)
        pic.label(x-82,416,'盘面',15,MUTED)
        pic.label(x-82,439,'磨损',15,MUTED)
        pic.label(x+24,416,h,19,INK,600,'middle',MONO)
        pic.label(x+24,439,e,19,SEA if j>=2 else MUTED,600,'middle',MONO)
    pic.label(32,494,'第 4 代回到第 2 代的盘面和磨损。每批只能接触一半位置，仍能补出另四个方向。',18,SEA,600,'start')
    return pic.close()


def paired():
    pic=Canvas(1080,553,'相同的三针片段，排成两种相反的次序')
    pic.label(32,76,'两个起点互为倒序后轮转。下划线标出交换位置的两枚针，右侧数字为整盘净圈数。',18,MUTED,400,'start')
    q=Press(CODES[6])
    for j,h in enumerate(['05272525','05252725']):
        path,t,_=q.path(h)
        assert t==5
        base=126+j*483
        pic.box(base-19,98,461,424,WHITE,12)
        pic.label(base+10,132,['甲','乙'][j],20,INK,700)
        pic.label(base+191,132,'刻针方向',17,MUTED)
        pic.label(base+387,132,'圈数',17,MUTED)
        for k,i in enumerate((0,1,2,5)):
            y=172+94*k
            if j==0:
                pic.label(60,y+14,f'第 {i} 代',17,MUTED,600)
            status=readout(path[i])
            tone=SEA if status in ('1','S') else RUST if status in ('-1','T') else MUTED
            tag='+1' if tone==SEA else '−1' if tone==RUST else '0'
            pic.row(base+22,y,path[i],42,tone,(3,5) if not i else ())
            pic.label(base+387,y+14,tag,24,tone,700,'middle',MONO)
    return pic.close()


def gap():
    pic=Canvas(1080,451,'单处缺针与两处相邻缺针')
    pic.label(32,76,'三个接触比例在完整盘上每次都给出相同结果。每行只缺一次，随后一直换新盘。',18,MUTED,400,'start')
    for x,s in [(98,'作用表'),(244,'单缺复原'),(524,'双缺后的稳定盘面'),(889,'双缺结果')]:
        pic.label(x,121,s,17,MUTED,600)
    for k,g in enumerate((5,6,7)):
        y=174+101*k
        pic.box(25,y-33,1030,88,WHITE,10)
        q=Press(CODES[g])
        _,t0,a=q.path('.1234567')
        _,t1,b=q.path('..234567')
        assert a==D and t0==(2,4,1)[k] and b==('72334566','54444555',D)[k]
        pic.label(98,y+16,g,24,INK,700)
        pic.label(244,y+16,f'{t0} 代',19,INK,600)
        color=(INK,RUST,SEA)[k]
        pic.row(363,y,b,46,color)
        pic.label(890,y+5,('正一圈，步长不齐','净零','原盘完全恢复')[k],19,color,600)
        pic.label(890,y+35,f'第 {t1} 代起稳定',16,MUTED)
    return pic.close()


def shifted():
    pic=Canvas(1080,520,'磨损总量相同，位置差一格')
    pic.label(32,75,'只把第一次偏移多出的磨损移一位。到第 3 代，两边的盘都一样，且都有四个 3 和四个 4。',18,MUTED,400,'start')
    for j in (0,1):
        values=history('05224460',j)
        h,e,m=values[3]
        next_h=values[4][0]
        assert h==D and m==('0246','0247')[j] and next_h==(D,'01234477')[j]
        center=275+j*530
        pic.box(center-249,102,498,388,WHITE,12)
        pic.label(center,140,['磨损留在原位','额外磨损移一位'][j],22,INK,700)
        pic.label(center,174,'第 3 代的接触座',16,MUTED)
        for i,(a,b) in enumerate(zip(h,e)):
            x=center-196+i*56
            selected=str(i) in m
            pic.label(x,205,i,16,MUTED,500,'middle',MONO)
            pic.box(x-23,215,46,52,SEA if selected else GRAY,6)
            pic.label(x,249,b,24,WHITE if selected else MUTED,700,'middle',MONO)
            if i in (6,7):
                pic.line(x-12,275,x+12,275,RUST,3)
        pic.label(center,308,'深色位置接触下一张盘',16,MUTED)
        pic.label(center,343,'第 4 代的刻针',16,MUTED)
        pic.row(center-196,378,next_h,56,SEA if not j else RUST,(5,6) if j else ())
        pic.label(center,466,['隔位两邻把每个缺位补回','位置 5 和 6 同时休息，角度走偏'][j],19,SEA if not j else RUST,600)
    return pic.close()


def tables():
    return {'handoff.svg':handoff(),'pair.svg':paired(),'gaps.svg':gap(),'shift.svg':shifted()}
