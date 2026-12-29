"""Display three registered eight-slot traces. Send --svg to standard output."""
from html import escape
import sys
from shutter import trace

TICKS = list(range(11,19))
CASES = (
    (1, 1, '先借 A', '第 1 拍加工', 'A 持续支着'),
    (2, 2, '先借 B', '第 2 拍加工', 'B 持续支着'),
    (1, 4, '先借 A', '挡至第 4 拍才加工', 'B 有一拍落下'),
)


def samples():
    for board, j, title, work, note in CASES:
        states, log, jobs, start = trace(8,2,5,5,1,4,board,j,False)
        assert start < TICKS[0]
        period = len(states)-start
        values = []
        for t in TICKS:
            i = start+(t-start)%period
            x, pending, a, b, lever = states[i]
            gate, side, fill = log[i]
            values.append((gate,fill,side,a,b))
        yield (title,work,note), list(zip(*values))


def diagram():
    ink, calm, light = '#132d3c', '#455f6b', '#dce7ec'
    colors = ('#a6b5bf','#046c68','#aa471d')
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1190" height="1036" '
             'viewBox="0 0 1190 1036" role="img">',
             '<title>一个八格两盘的装置，三种起步留下不同的跳板支撑</title>']
    def box(x,y,w,h,c,bend=0):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{bend}" fill="{c}"/>')
    def text(x,y,s,font=21,c=ink,bold=400,center=False):
        anchor = 'middle' if center else 'start'
        parts.append(f'<text x="{x}" y="{y}" font-family="sans-serif" text-anchor="{anchor}" '
                     f'font-size="{font}" font-weight="{bold}" fill="{c}">{escape(str(s))}</text>')
    def dot(x,y,c,radius):
        parts.append(f'<circle cx="{x}" cy="{y}" fill="{c}" r="{radius}"/>')
    box(0,0,1190,1036,'#f2f6f7')
    text(40,58,'同样八拍两盘，谁把闲置的跳板托住？',36,ink,700)
    text(42,106,'八格两盘。第 0 拍借板一次，第 4 拍恢复固定轨，随后两块跳板都没有盘再走。',22,calm)
    text(42,166,'起步条件',19,calm)
    text(286,166,'稳定后的拍号',19,calm)
    for i,t in enumerate(TICKS):
        text(480+89*i,166,t,20,calm,600,True)
    names = ['固定轨送盘','上料推摆杆','滚轮压哪块','A 剩余拍数','B 剩余拍数']
    for j, (captions, data) in enumerate(samples()):
        y = 184+j*247
        box(24,y,1142,229,'#ffffff',15)
        text(49,y+58,captions[0],28,ink,700)
        text(49,y+99,captions[1],21,calm)
        text(49,y+176,captions[2],22,colors[1 if not j else 2],700)
        box(256,y+24,1,180,light)
        for row,line in enumerate(data):
            cy = y+33+40*row
            text(286,cy+7,names[row],20,calm)
            for i,val in enumerate(line):
                cx = 480+i*89
                if row < 2:
                    if val and row == 0:
                        box(cx-14,cy-7,28,14,ink,3)
                    else:
                        dot(cx,cy,ink if val else light,9 if val else 3)
                elif row == 2:
                    if val:
                        box(cx-24,cy-16,48,32,colors[val],9)
                        text(cx,cy+7,'AB'[val-1],21,'#ffffff',700,True)
                    else:
                        dot(cx,cy,light,3)
                else:
                    if val:
                        box(cx-40,cy-15,80,30,'#dbefeb' if row==3 else '#f9e7dc',4)
                    text(cx,cy+7,val,20,colors[row-2] if val else '#738590',600 if val else 400,True)
    text(41,954,'上料后的下一拍，滚轮若被压下就托 A，其余时候托 B。同拍的上料要等下一拍才生效。',20,ink)
    text(41,995,'一次按压从下一拍起支撑 5 拍。表中数字是拍初余时，0 表示跳板已经落下。',20,calm)
    parts.append('</svg>')
    return '\n'.join(parts)+'\n'


if __name__ == '__main__':
    if sys.argv[1:] == ['--svg']:
        print(diagram(),end='')
    else:
        print('第 0 拍借板，第 4 拍恢复固定轨。滚轮在上料后一拍会托 A，否则托 B。')
        for title, rows in samples():
            print('　'.join(title))
            print('拍号    ', *TICKS)
            for i,name in enumerate(['送盘','上料','滚轮','余 A','余 B']):
                print(name,'   ',' '.join(f'{(".AB"[v] if i==2 else v):>2}' for v in rows[i]))
