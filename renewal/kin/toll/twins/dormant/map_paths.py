"""Compact plots of all physical states, including the blank ones."""
from . import draw as q, world as w,cold,trajectory as tr
from .surface import require

PAIR={'F':'免费','P':'每次接线扣一分'}
COLOR={'origin':q.SEA,'same':'#D9EFEA','other':'#FBE0D5','both':'#DDE6F0','none':'#E8E8E2'}


def mark(b,t,edge):
    if edge is None:
        return 'empty'
    if edge==w.start(b,t):
        return 'origin'
    return {t:'same','X' if t=='Y' else 'Y':'other','XY':'both','-':'none'}[w.effect(b,edge)]


def state(f,b,z,e,x,y,wide=47,high=28):
    kind=mark(b,z,e)
    if kind=='empty':
        f.dot(x,y,3.3,'#AEBDBE')
    else:
        f.rect(x-wide/2,y-high/2,wide,high,COLOR[kind],4)
        f.text(x,y+7,e,20,'#FFFFFF' if kind=='origin' else
               q.RUST if kind=='other' else q.INK,600,'middle',True)


def legend(f,y):
    entries=[(44,'origin','原端点'),(207,'same','等效换线'),(380,'other','反向'),(535,'both','两解都行'),
             (729,'none','两解都不行'),(956,'empty','空置')]
    for x,key,title in entries:
        if key=='empty':
            f.dot(x+13,y,4,'#AEBDBE')
        else:
            f.rect(x,y-11,27,22,COLOR[key],3)
        f.text(x+38,y+7,title,19,q.MID)


def map_all(h,a,n=12):
    require(len(w.SEEDS)==14 and n==12,'layout')
    data=cold.compute(h,n)
    v=data[a]
    f=q.Figure(1160,1436,f"十二代出口 · {PAIR[a]}",
             '逐行动作按初始底图编号回译，点表示没有线。收费与免费分开。各行目标为 X 或 Y。')
    f.text(46,51,'十二次换人    /    '+PAIR[a],21,q.SEA,600)
    f.text(46,105,'哪一代还有线，哪一代已经留空',38,q.INK,700)
    f.text(46,151,'每行只跟一个起点。数字是统一编号后的两个端点，颜色表示它与本行起点的关系。',22,q.MID)
    legend(f,201)
    f.line(45,235,1110,235,q.FAINT,2)
    f.text(67,274,'图',21,q.MID,500,'middle')
    f.text(135,274,'方向',21,q.MID,500,'middle')
    f.text(218,274,'起点',21,q.MID,500,'middle')
    for g in range(1,n+1):
        f.text(305+g*67,274,g,21,q.MID,600,'middle',True)
    f.text(292,274,'代',19,q.MID,400,'middle')
    for j,b in enumerate(w.SEEDS):
        y=316+j*73
        if j%2==0:
            f.rect(40,y-17,1079,65,'#F1F3EE',6)
        f.text(67,y+22,f'{b:02}',21,q.INK,600,'middle',True)
        for idx,z in enumerate('XY'):
            row=next(x for x in v['rows'] if x['seed']==b and x['target']==z)
            yy=y+idx*31
            f.text(135,yy+6,z,19,q.MID,500,'middle',True)
            f.text(218,yy+6,row['start'],21,q.INK,600,'middle',True)
            for g,e in enumerate(row['word'],1):
                state(f,b,z,e,305+g*67,yy)
    f.line(263,295,263,1319,q.FAINT,1.5)
    f.line(45,1333,1110,1333,q.FAINT,2)
    f.text(46,1372,f"336 次交件，{v['totals']['any_wire']} 次写线，"
           f"{v['totals']['blank_return']} 次从空入口写回原端点。",23,q.INK,600)
    f.text(46,1411,'深绿表示本代写出的端点相同。判断连续性需从左往右逐格检查。',20,q.MID)
    return f.finish()


def contrast(h):
    d=cold.compute(h,12)
    f=q.Figure(1160,688,'前十二代当代命中与连续保留的对照',
               '比较每代仍能指定起始分组的出口与起点以来从未中断的出口。另列收费条件中写线次数。')
    f.text(47,54,'14 张图    /    每代 56 位新访客',21,q.SEA,600)
    f.text(47,112,'这一代有，和一路都有',43,q.INK,700)
    f.text(47,157,'每种费用各 28 条轨迹。写出原方向允许换成效果相同的另一条线。',22,q.MID)
    f.line(46,190,1112,190,q.FAINT,1.6)
    f.text(47,230,'换人代数',20,q.MID,500)
    for g in range(1,13):
        x=319+(g-1)*69
        f.text(x,230,g,21,q.MID,600,'middle',True)
    for j,(label,a,k,tone) in enumerate([('免费 · 写出任意线','F','any_wire',q.BLUE),
             ('免费 · 本代原方向','F','code',q.SEA),('免费 · 原方向从未断','F','functional',q.SEA),
             ('收费 · 写出任意线','P','any_wire',q.RUST),('收费 · 本代原方向','P','code',q.SEA),
             ('收费 · 原方向从未断','P','functional',q.SEA)]):
        y=280+j*55+(19 if j>=3 else 0)
        f.text(47,y+7,label,21,q.INK,500)
        for g,r in enumerate(d['periods'],1):
            x=319+(g-1)*69
            v=r[a][k]
            f.rect(x-28,y-21,56,42,tone if v else '#E8ECE8',5)
            f.text(x,y+8,v,23,'white' if v else '#6C7C7B',600,'middle',True)
    f.line(46,621,1112,621,q.FAINT,1.6)
    f.text(46,659,'每次留空都算中断。每次重现只计在出现的那一代，不向前补记。',21,q.MID)
    return f.finish()


if __name__=='__main__':
    h=tr.collect(12)
    q.save('free.svg',map_all(h,'F'))
    q.save('charged.svg',map_all(h,'P'))
    q.save('continuity.svg',contrast(h))
