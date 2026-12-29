"""Draw the three selected edge histories from the first precommitted example."""
from html import escape
from itertools import groupby
from world import ROOT, read
import sys


def figure():
    r = {int(v['t']):v for v in read('trace.csv') if v['case']=='fault' and v['ring']=='87'}
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="508" viewBox="0 0 1120 508" role="img" aria-labelledby="title desc">',
           '<title id="title">第 87 圈，旧膜消失后，车又在另一处留下新膜</title>',
           '<desc id="desc">5 号边在第 9 拍拨车，第 16 拍末干。0 号边在第 20 拍补膜，第 40 拍拨车。1 号边在第 4 拍末干，第 32 拍补回，第 41 拍重新拨车。</desc>',
           '<rect width="1120" height="508" fill="#fafaf6"/>',
           '<g font-family="PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif">']
    ink, muted = '#173c3c', '#456363'
    def label(x,y,s,size=17,color=ink,anchor='start',weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(str(s))}</text>')
    def line(x,y,z,w,color,width=1):
        out.append(f'<path d="M{x} {y} L{z} {w}" fill="none" stroke="{color}" stroke-width="{width}"/>')
    def at(t):
        return 255+14*t
    label(36,47,'痕迹之间，隔着四拍',30,ink,weight=600)
    label(36,80,'第 87 圈　·　色带表示拍末有膜，圆点表示移动前拨车。只画三条边。',18,muted)
    label(1080,48,'原野　09   /   00',16,muted,anchor='end')
    for t in (-12,0,4,9,16,20,32,40,48,56):
        x=at(t)
        line(x,125,x,385,'#dce4df')
        label(x,116,str(t).replace('-', '−'),15,muted,'middle')
    label(1084,116,'拍',15,muted,'end')
    for e,y,color,title in [(5,176,'#b56430','旧膜'),(0,265,'#167b75','新膜'),(1,352,'#365f99','目标')]:
        label(22,y+3,title,19,color,weight=600)
        label(22,y+24,str(e)+' 号边',15,muted)
        line(at(-12),y,at(58),y,'#dce4df',4)
        for wet,group in groupby(range(-12,58),key=lambda t:int(r[t+1]['q'+str(e)])>0):
            ticks=list(group)
            if wet:
                line(at(ticks[0]),y,at(ticks[-1]+1),y,color,10)
        for t in range(-12,58):
            if int(r[t]['scan'])==e and int(r[t]['flipped']):
                out.append(f'<circle cx="{at(t)}" cy="{y}" r="10" fill="{color}" stroke="#fafaf6" stroke-width="3"/>')
    label(at(-12),154,'−12　留下',16)
    label(at(9),154,'9　拨车',16,ink,'middle')
    label(at(16),204,'16　干',16,ink,'middle')
    label(at(33),154,'33　不再拨车',16,ink,'middle')
    label(at(48),154,'48　再涂',16,ink,'middle')
    label(at(16),244,'16　没有拨车',16,ink,'middle')
    label(at(20),295,'20　留下',16,ink,'middle')
    label(at(40),244,'40　拨车',16,ink,'middle')
    label(at(0),331,'0　漏涂',16,ink,'middle')
    label(at(4),381,'4　干',16,ink,'middle')
    label(at(32),381,'32　补回',16,ink,'middle')
    label(at(41),331,'41　拨车',16,ink,'middle')
    out.append(f'<path d="M{at(9)} 411 v9 H{at(19)} v-9" stroke="{ink}" stroke-width="2" fill="none"/>')
    label(36,469,'在第 9 至 19 拍任一拍末擦净六条边，车仍逐拍走同一条路。第 8 或第 20 拍擦净，走法会变。',19,ink)
    out.append('</g></svg>')
    return '\n'.join(out)+'\n'


if __name__ == '__main__':
    svg = figure().encode()
    dest = ROOT/'pulse.svg'
    if sys.argv[1:]==['--write']:
        with dest.open('xb') as f:
            f.write(svg)
    assert dest.read_bytes() == svg
    print('pulse.svg matched')
