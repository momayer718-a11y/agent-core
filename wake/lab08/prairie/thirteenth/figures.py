"""Static diagrams drawn only from the accompanying tables."""
from fractions import Fraction
from html import escape
from audit_tracks import table

INK = '#172E3C'
MUTED = '#415A66'
JADE = '#00675B'
OCHRE = '#A53C18'
MINT = '#D6F3E9'
SAND = '#FDE5D7'
PALE = '#EDF2F2'
GREY = '#D3DEDF'
WHITE = '#FFFFFF'
FONT = 'PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif'


class Sheet:
    def __init__(self,height,title,alt):
        self.nodes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="{height}" '
                      f'viewBox="0 0 1024 {height}" role="img">',
                      '<title>'+title+'</title>','<desc>'+alt+'</desc>']
        self.box(0,0,1024,height,WHITE)
        self.text(40,57,title,33,INK,700)

    def text(self,x,y,line,size=20,tint=INK,bold=400,anchor='start'):
        self.nodes.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
                          f'font-weight="{bold}" fill="{tint}" text-anchor="{anchor}">{escape(str(line))}</text>')

    def mid(self,x,y,line,size=20,tint=INK,bold=400):
        self.text(x,y,line,size,tint,bold,'middle')

    def box(self,x,y,w,h,tint,rounding=0,stroke='none'):
        self.nodes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rounding}" '
                          f'fill="{tint}" stroke="{stroke}" stroke-width="2"/>')

    def dot(self,x,y,r,tint):
        self.nodes.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{tint}"/>')

    def path(self,points,tint,width=2):
        pts = ' '.join(f'{x},{y}' for x,y in points)
        self.nodes.append(f'<polyline points="{pts}" fill="none" stroke="{tint}" '
                          f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')

    def rendered(self):
        return '\n'.join(self.nodes+['</svg>',''])


def relay():
    p = Sheet(662,'最后只差一只错车没碰过的道岔','比较照走和不发的道岔位置，差异从原处移到编号六。')
    track = {(int(r['h']),r['branch']):r for r in table('relay')}
    p.text(40,96,'实测从 0 到 0，照着记录再走却到 3。此后六辆车都从其他入口来。',21,MUTED)
    for i,(color,label) in enumerate(((OCHRE,'错车碰过，位置仍不同'),(JADE,'错车没碰过，位置不同'),(GREY,'两组位置相同'))):
        x = (40,377,721)[i]
        p.box(x,122,22,22,color,5)
        p.text(x+34,141,label,19,MUTED,500)
    p.mid(102,201,'刚过的车',19,MUTED,600)
    p.mid(841,201,'照走读数',19,MUTED,600)
    p.mid(944,201,'不发读数',19,MUTED,600)
    direct = (0,3,5,7)
    for i in range(8):
        x = 222+68*i
        p.mid(x,201,'岔 '+str(i),18,OCHRE if i in direct else INK,600)
    for h in range(7):
        y = 236+47*h
        if h==6:
            p.box(34,y-21,954,43,MINT,10)
        f,n = track[h,'F'],track[h,'N']
        p.mid(102,y+7,'错车之后' if h==0 else '入口 '+track[h-1,'F']['next_entry'],19,INK,500)
        diff = int(f['points'])^int(n['points'])
        for i in range(8):
            x = 222+68*i
            if diff>>i&1:
                p.box(x-23,y-16,46,32,OCHRE if i in direct else JADE,5)
                p.mid(x,y+8,'≠',22,WHITE,700)
            else:
                p.dot(x,y,5,'#A6B9BD')
        for x,s in ((841,f),(944,n)):
            lit = s['read']=='0'
            p.mid(x,y+8,s['read'],25,JADE if lit else INK,700 if lit else 400)
    assert track[6,'F']['reset_since_start']==track[6,'N']['reset_since_start']=='255'
    p.path(((40,562),(984,562)),GREY)
    p.text(40,600,'第六辆过后，两组每只道岔都已各自闲足两拍，末次闲置龄也逐只相同。',21,INK,600)
    p.text(40,634,'此时唯有 6 号岔位置不同。下一辆若从 0 进，照走组去 0，不发和三个另发组都去 2。',19,MUTED)
    return p.rendered()


def calendar():
    p = Sheet(838,'换个轮末再看，这个出口还独有吗','上图为同环错开一轮。下图只有照走组能在循环轮末到零。')
    p.text(40,95,'每格为该轮末从 0 出发会到的出口。深绿标出旧出口 0，橙框标出所有条件都通过的时刻。',19,MUTED)
    data = list(table('calendar'))
    tags = ('F','N','A1','A2','A3')
    labels = ('照走','不发','另发 1','另发 2','另发 3')
    for top,case,title,note in (
            (150,'calendar','只是同一条环上相差一轮','不发组下一轮就到 0。两组依次经过的是同一批道岔状态。'),
            (491,'separate','只有照走组在循环轮末能到 0','照走组每三轮到 0 一次。其他四组无论等多少轮都没有这个出口。')):
        p.text(40,top,title,25,INK,700)
        rows = [r for r in data if r['case']==case and r['offset']!='-']
        cols = len(rows)//5
        w = 840//cols
        x0 = 141
        p.mid(83,top+40,'偏移',17,MUTED)
        for j in range(cols):
            col = [r for r in rows if int(r['offset'])==j]
            x = x0+j*w
            mark = col[0]['passes_here']=='1'
            p.mid(x+w//2,top+40,j,19,OCHRE if mark else MUTED,600)
            for k,(lab,tag) in enumerate(zip(labels,tags)):
                y = top+52+39*k
                if not j:
                    p.mid(83,y+24,lab,18,INK,600)
                value = next(r['read'] for r in col if r['branch']==tag)
                p.box(x+5,y,w-10,33,JADE if value=='0' else PALE,6)
                p.mid(x+w//2,y+24,value,22,WHITE if value=='0' else INK,600)
            if mark:
                p.box(x+1,top+48,w-2,197,'none',8,OCHRE)
        p.text(40,top+283,note,20,MUTED)
    p.path(((40,460),(984,460)),GREY)
    p.text(40,816,'两例均按各自的固定行程重复。偏移 0 从五组进入共同的重复段时算起。',17,MUTED)
    return p.rendered()


def erase():
    p = Sheet(686,'同样三个人，只换先后','左图为曾通过的历史中状态仍不同的比例。右图为构造行程下仍未合并的装置数。')
    p.text(40,96,'两种问题的分母不同。左边从曾经通过的轮末算起，右边覆盖所有装置和所有允许的过去。',19,MUTED)
    p.text(40,150,'每轮独立抽取顺序',24,INK,700)
    p.text(535,150,'给所有装置同一份行程表',24,INK,700)
    p.text(40,184,'旧记录中，照走和不发的状态仍不同',19,MUTED)
    p.text(535,184,'仍保留两种或更多末态的装置数',19,MUTED)
    p.path(((503,123),(503,588)),GREY)
    row = next(r for r in table('forget') if r['L']=='all' and r['claim']=='old')
    for idx,t in enumerate((1,3,6,12)):
        x = 49+idx*110
        ratio = Fraction(row['low'+str(t)])
        size = round(ratio*318)
        p.box(x,222,81,318,PALE,6)
        p.box(x,540-size,81,size,JADE,6)
        p.mid(x+40,571,f'{t} 轮',19,MUTED)
        p.mid(x+40,576-size,f'{float(ratio):.2%}',18,WHITE,700)
    p.text(40,622,'5,760 份旧记录，各自先等权抽一个通过轮末。',18,INK,600)
    p.text(40,653,'状态还有差别，也可能已到不了旧出口。',18,MUTED)
    remaining = [1728]+[int(r['remaining']) for r in table('erasure')]
    def X(i):
        return 560+round(407*i/116)
    def Y(q):
        return 540-round(q*301/1728)
    for i in (0,20,40,60,80,100,116):
        p.mid(X(i),571,i,17,MUTED)
    for count in (1728,1296,864,432,0):
        p.path(((X(0),Y(count)),(X(116),Y(count))),GREY,1)
    p.path([(X(i),Y(z)) for i,z in enumerate(remaining)],OCHRE,4)
    for i in (0,20,40,60,100,116):
        y = Y(remaining[i])
        p.dot(X(i),y,6,OCHRE)
        p.mid(X(i)+(30 if i==20 else 23 if not i else 12),y-15,format(remaining[i],','),18,OCHRE,700)
    p.text(535,622,'116 轮后，1,728 台各自只剩一种可能。',18,INK,600)
    p.text(535,653,'横轴为轮数。这张表按状态图构造，未求最短。',18,MUTED)
    return p.rendered()


def run():
    return {'relay.svg':relay(),'calendar.svg':calendar(),'erase.svg':erase()}
