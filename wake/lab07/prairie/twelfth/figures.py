"""Static diagrams. States, comparisons and the parameter window come from the tables."""
from html import escape
from plate import BLANK, decode, hit, read, wear, rows, compact
from brush import key
from erase import relabel

INK = '#152c3b'
SLATE = '#465d6e'
LINE = '#cedade'
GREY = '#eef3f5'
TEAL = '#00665d'
MINT = '#def3eb'
RED = '#9e3a17'
PEACH = '#ffead9'
WHITE = '#ffffff'


class Drawing:
    def __init__(self,height,section,title,note):
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="{height}" '
            f'viewBox="0 0 1160 {height}" role="img">',
            f'<title>{escape(title)}</title><desc>{escape(note)}</desc>',
            '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
        self.box(0,0,1160,height,WHITE,0)
        self.box(36,30,7,70,TEAL,3)
        self.text(61,46,section,17,TEAL,650,'start')
        self.text(60,90,title,32,INK,680,'start')
        self.text(37,135,note,19,SLATE,480,'start')
        self.line(37,161,1123,161)

    def text(self,x,y,s,size=19,tint=INK,weight=550,anchor='middle'):
        self.items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{tint}" '
                          f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def box(self,x,y,w,h,color,r=7,stroke=None):
        edge = f' stroke="{stroke}" stroke-width="3"' if stroke else ''
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                          f'rx="{r}" fill="{color}"{edge}/>')

    def line(self,x,y,u,v,color=LINE,width=2):
        self.items.append(f'<path d="M{x} {y} L{u} {v}" stroke="{color}" stroke-width="{width}"/>')

    def matrix(self,x,y,h,d=53,colors=None,stroke=None,axis=True):
        if axis:
            for i in range(3):
                self.text(x+(i-1)*d,y-d*1.77,f'列 {i}',15,SLATE)
                self.text(x-d*1.82,y+(i-1)*d+5,i,16,SLATE)
        for k,v in enumerate(h):
            r,c = divmod(k,3)
            u,b = x+(c-1)*d,y+(r-1)*d
            bg,fg = (colors or {}).get(k,(GREY,INK))
            self.box(u-d/2+2,b-d/2+2,d-4,d-4,bg,7,(stroke or {}).get(k))
            self.text(u,b+7,v,21,fg,650)

    def result(self):
        return '\n'.join(self.items+['</g>','</svg>',''])


def find(name,**filters):
    return next(r for r in read(name) if all(r[k]==str(v) for k,v in filters.items()))


def learning():
    pic = Drawing(626,'01    两次示范   /   每格加 5，超过 8 卸空',
                  '从没滑过的行 2，为什么会选列 2？',
                  '四次动作只碰行 0、列 0、行 1、列 1。橙底为本次触碰，绿底是因两次接触过近而卸空的格子，数字是剩余屑量。')
    s = BLANK
    for idx,(track,pause,stamp) in enumerate([(0,0,0),(3,1,1),(1,2,3),(4,1,4)]):
        x = 177+273*idx
        aged = wear(s,pause)
        s = hit(aged,track,5,8)
        if idx:
            pic.line(x-143,191,x-143,480)
        tag = ('行 ' if track<3 else '列 ')+str(track%3)
        pic.text(x-10,201,f'第 {stamp} 拍    滑过{tag}',20,INK,650)
        colors = {i:((PEACH,RED) if v else (TEAL,WHITE)) for i,v in enumerate(s) if v!=aged[i]}
        if idx>=1:
            colors[0] = (TEAL,WHITE)
        pic.matrix(x,338,s,53,colors,{8:TEAL} if idx==3 else {})
        pic.text(x-8,460,['三个位置各加 5','4 加 5，交点卸空','3 加 5，恰好不卸','又卸空一个交点'][idx],18,SLATE)
    r = find('initial',law='drop',p=5,H=8,i=1,j=2)
    assert compact(s)==r['base'] and rows(s)=='012'
    pic.box(37,508,1086,88,MINT)
    pic.text(61,545,'每行选屑最少的出口',21,TEAL,700,'start')
    pic.text(61,579,'前两个零来自卸料。最后一格一直是零，同一行的另外两格还剩 2 和 5，因此它也成为唯一选择。',19,INK,500,'start')
    return pic.result()


def calendar():
    rec = [r for r in read('steps') if r['order']=='210' and r['arm']=='out' and
           tuple(r[z] for z in ('p','H','i','j','w'))==('6','10','1','2','0') and r['cycle']=='1']
    assert len(rec)==3 and [q['n'] for q in rec]==['7','8','9']
    pic = Drawing(567,'02    只让出口留屑   /   循环里的三次请求',
                  '每一颗都送对，三行却给出了同一个答案',
                  '橙框标出实际询问的入口，深绿色是每行唯一最低的位置。这三次请求按相同顺序反复到来。')
    for n,r in enumerate(rec):
        x = 224+359*n
        q = int(r['query'])
        h = decode(r['h'])
        assert rows(h)==str(q)*3
        pic.text(x-9,204,f'第 {int(r["n"])+1} 颗     问行 {q}',21,INK,650)
        pic.matrix(x,343,h,52,{3*k+q:(TEAL,WHITE) for k in range(3)})
        pic.box(x-109,343+52*(q-1)-14,28,28,'none',5,RED)
        pic.text(x-9,462,f'三行都会选列 {q}',20,TEAL,650)
        if n<2:
            pic.text(x+167,350,'→',30,SLATE)
    pic.text(580,530,'下一颗若换个入口，沿原日历准备好的出口就会送错。',20,RED,600)
    return pic.result()


def window():
    rows_ = {int(r['H']):r['board'] for r in read('brush')
             if (r['p'],r['i'],r['j'])==('16','1','2')}
    pic = Drawing(646,'03    完整使用保证   /   p 为 16，i 为 1，j 与 w 为 2',
                  '140 万种条件，只有一种能保证同一行连用三次',
                  '纵向是整槽卸料的容量 H，横向是磨损时的刷面 B。每格数字是同一行可以连续使用的最大保证次数。')
    palette = {'.':(GREY,SLATE),'0':(PEACH,RED),'1':('#c8ebe2',TEAL),'2':('#23857e',WHITE),'3':('#064a46',WHITE)}
    pic.text(43,197,'H',18,SLATE)
    for t,B in enumerate(range(8,19)):
        pic.text(103+52*t,197,B,17,SLATE)
    for u,H in enumerate(range(22,32)):
        y = 231+37*u
        pic.text(43,y+6,H,17,SLATE)
        for t,B in enumerate(range(8,19)):
            x = 103+52*t
            z = rows_[H][(B-1)*7+2]
            bg,fg = palette[z]
            pic.box(x-24,y-16,48,33,bg,5)
            pic.text(x,y+6,z if z!='.' else '·',19,fg,650)
    pic.line(685,189,685,585)
    pic.text(726,222,'每次能长期保持什么',22,INK,650,'start')
    for n,(z,text) in enumerate([('.','起初就没读对三行'),('0','起初正确，交替使用也可能失败'),
                                 ('1','只要相邻两次入口不同'),('2','每轮三行随意换序也能答'),
                                 ('3','可连用三次，第四次有反例')]):
        y = 266+48*n
        bg,fg = palette[z]
        pic.box(726,y-15,40,31,bg,6)
        pic.text(746,y+6,z if z!='.' else '·',18,fg,650)
        pic.text(782,y+6,text,17,INK,500,'start')
    pic.line(726,496,1116,496)
    pic.text(726,535,'图中只截取 H 从 22 到 31、B 从 8 到 18。',16,SLATE,500,'start')
    pic.text(726,568,'所有时距和材料中，也仅这一格达到 3。',16,SLATE,500,'start')
    pic.text(43,618,'B 过低，未用的格子太快见底。B 过高，下一次可能提前整格卸空。',18,SLATE,500,'start')
    return pic.result()


def twin():
    params = dict(g=1,x=0,r=0,c=2)
    table = find('graphs',g=1)
    k = key(table)
    row = find('example1',**params,result='S210')
    pre = decode(find('before1',g=1,x=0)['h'])
    forced = k.produce(pre,'0','2')
    other = relabel(pre,'210')
    assert k.step(other,'0')[0]=='2'
    actual = k.step(other,'0')[1]
    old,new = k.step(forced,'1'),k.step(actual,'1')
    assert old==new and old[0]=='1' and row['h']==compact(old[1])
    assert sum(a!=b for a,b in zip(forced,actual))==1
    pic = Drawing(722,'04    两段历史   /   第一组材料',
                  '答案先变了，最后两份屑在下一颗才消失',
                  '两份示范只改出口。中间一步同样从行 0 去列 2，上板人为拨偏，下板自然走到。最后都从行 1 去列 1。')
    xs = [351,646,942]
    for x,t in zip(xs,['刚看过示范','都走 0 到 2','再走 1 到 1']):
        pic.text(x,202,t,21,INK,670)
    for j,plates in enumerate(((pre,forced,old[1]),(other,actual,new[1]))):
        y = 318+184*j
        tint = [RED,TEAL][j]
        pic.text(43,y-10,['原配法 012','原配法 210'][j],21,tint,680,'start')
        pic.text(43,y+26,['第一颗拨偏','全程自然走'][j],17,SLATE,480,'start')
        for n,(x,h) in enumerate(zip(xs,plates)):
            style = {6:(tint,WHITE)} if n==1 else {z:(MINT,INK) for z in range(9)} if n==2 else {}
            pic.matrix(x,y,h,49,style,axis=False)
            if n<2:
                pic.text(x+146,y+8,'→',28,SLATE)
    pic.box(37,611,1086,82,MINT)
    pic.text(60,645,'中间两板已都选 210，只差行 2 列 0 这一格。下一颗没碰它，三拍磨损让 2 和 0 都变成 0。',19,INK,580,'start')
    pic.text(60,675,'此后再给相同入口，完整屑量和走法都会一样。单靠这块板，旧任务已经无法区分。',18,TEAL,580,'start')
    return pic.result()


def tables():
    return {'learning.svg':learning(),'calendar.svg':calendar(),'window.svg':window(),'twin.svg':twin()}
