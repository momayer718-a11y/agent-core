"""A static schematic and four snapshots generated from the witness."""
from html import escape
from demo import disturbances,snapshot
from shop import run


def draw():
    dark,grey,green,pale = '#142E36','#415E66','#006B61','#BFDCD5'
    orange,faint,paper = '#AA400F','#E8EEEF','#F8FAF9'
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 1070" width="1440" height="1070" role="img" aria-labelledby="title desc">',
           '<title id="title">一次让行和六个回收口的退板过程</title>',
           '<desc id="desc">去程和回程各经过每个工位一次，工位二在第六和第二十七拍各有一份晚一拍。第零拍有三十六块导板，第四十五拍只剩六块。</desc>']
    def box(x,y,w,h,fill,r=0,stroke='none',sw=0):
        doc.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def text(x,y,s,size=22,color=dark,bold=False,center=False):
        font = 'system-ui, PingFang SC, Microsoft YaHei, sans-serif'
        doc.append(f'<text x="{x}" y="{y}" text-anchor="{"middle" if center else "start"}" font-family="{font}" font-size="{size}" font-weight="{680 if bold else 440}" fill="{color}">{escape(str(s))}</text>')
    def mid(x,y,s,size=22,color=dark,bold=False):
        text(x,y,s,size,color,bold,True)
    def path(d,col,w=3):
        doc.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
    box(0,0,1440,1070,paper)
    box(54,47,7,46,green,3)
    text(82,83,'路口只让一拍，回收台到第 45 拍才分清',41,dark,True)
    text(81,128,'六处工位，每处去程和回程都在做正常工作。第一辆横车过后，再没有车来占道。',24,grey)
    box(54,164,656,341,'#FFFFFF',18,'#D4DFDE',2)
    box(730,164,656,341,'#FFFFFF',18,'#D4DFDE',2)
    text(79,207,'搬运环',27,green,True)
    text(200,206,'数字为工位号，小字为受影响的拍号',20,grey)
    x0 = 142
    waypoints = disturbances()
    path('M142 293 H605 Q666 293 666 344 Q666 395 605 395 H142 Q90 395 90 344 Q90 293 142 293','#8BA7A8',6)
    for i in range(6):
        x = x0+91*i
        for k,y in enumerate((293,395)):
            hot = i==2
            box(x-25,y-24,50,48,green if hot else faint,9)
            mid(x,y+9,i,24,'white' if hot else dark,True)
            mid(x,252 if not k else 449,waypoints[i][k],20,green if hot else grey,hot)
        if i<5:
            path(f'M{x+41} 286 l 7 7 -7 7 M{x+50} 388 l -7 7 7 7',grey)
    path('M187 265 v 52 m -7 -8 l 7 8 7 -8',orange,5)
    mid(383,352,'去程向右，回程向左',22,grey)
    mid(381,484,'第 0 拍让行，工位 2 在第 6 和 27 拍各迟发一份。',21,dark)
    text(758,207,'远端回收台',27,green,True)
    text(938,206,'以工位 2 的工件和回收口 3 为例',20,grey)
    times = waypoints[2]
    for i,(title,lag) in enumerate((('工件到达入口',5),('走到第二处',8),('走到第三处',11),('夹具到达回收口',8))):
        y = 225+i*53
        highlight = lag==8
        box(756,y,606,45,'#DEF0EB' if highlight else '#F4F6F6',8)
        text(770,y+31,title,21,green if highlight else grey,highlight)
        for j,t in enumerate(times):
            mid(1040+129*j,y+31,f'第 {t+lag} 拍',21,green if highlight else grey,highlight)
        if highlight:
            mid(1300,y+30,'同拍',19,green,True)
    text(759,465,'表中每拍各有一件晚到。第二处与回收口一起动，',21,grey)
    text(759,491,'两端没有相对滑动，牵住导板的摩擦片得以保留。',21,grey)
    text(55,565,'各回收口还能通向哪些箱',29,dark,True)
    for x,col,label in ((751,faint,'已退出'),(919,pale,'仍有多块'),(1120,green,'该口只剩一块')):
        box(x,544,23,23,col,5)
        text(x+34,564,label,20,grey)
    rec = run(True,3,'reset')
    for k,t in enumerate((0,27,36,45)):
        cx = (210,550,890,1230)[k]
        state = snapshot(rec,t)
        live = sum(z.bit_count() for z in state)
        box(cx-153,594,306,350,'#FFFFFF',16,'#D9E2E2',1)
        mid(cx,635,f'第 {t} 拍    留 {live} 块',24,green if t==45 else dark,True)
        left,y0 = cx-86,680
        mid(left-32,668,'口',17,grey)
        for i in range(6):
            mid(left+34*i+14,668,i,17,grey)
        for i,mask in enumerate(state):
            mid(left-32,y0+34*i+22,i,17,grey)
            for j in range(6):
                fill = (green if mask.bit_count()==1 else pale) if mask>>j&1 else faint
                box(left+j*34,y0+i*34,29,29,fill,5)
        mid(cx,919,('全部候选都在','仍有多种去向','强制恢复车距','一口只通一箱')[k],21,orange if t==36 else grey,t==36)
    text(57,991,'每行是回收口，每列是工件箱。第 36 拍后，在途物料仍陆续到达，把余下五块错误导板磨松。',23,grey)
    text(57,1035,'第 5 至 46 拍投对 48 / 168 份。第 47 至 82 拍投对 144 / 144 份。',24,green,True)
    doc.append('</svg>')
    return '\n'.join(doc)+'\n'


if __name__=='__main__':
    print(draw(),end='')
