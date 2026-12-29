"""Draw the same bead in two recorded histories. No script or linked assets."""
import csv
from html import escape
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
INK, LIGHT, LINE = '#152b38', '#617383', '#d6e0e3'
GREEN, RED, OCHRE = '#006d61', '#a53b29', '#895019'


def draw():
    with (ROOT/'family_trace.csv').open(encoding='utf-8', newline='') as f:
        data = {(r['mode'],int(r['t'])):r for r in csv.DictReader(f) if r['m']=='28'}
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 708" width="1100" height="708" role="img">',
             '<title>同一颗丙珠在两条轨道上的位置</title>',
             '<desc>上道口第六拍改判，乙第十拍挡丙。丙第十三拍恰在二号脚。若乙第六拍先过，这颗丙珠会早一拍离开，三脚同空。</desc>',
             '<g font-family="system-ui, sans-serif">']

    def box(x,y,w,h,fill,r=0):
        lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def label(x,y,s,n=21,color=INK,bold=500,align='middle'):
        lines.append(f'<text x="{x}" y="{y}" font-size="{n}" fill="{color}" font-weight="{bold}" text-anchor="{align}">{escape(str(s))}</text>')

    def cx(t):
        return 232+(t-6)*110

    box(0,0,1100,708,'#f6f9fa')
    label(38,52,'滚筒早到一拍，就错过了第 13 拍',32,INK,700,'start')
    label(39,86,'跟踪丙环初始第 18 格的滚筒。格号看拍前，通行和等待发生在本拍。',20,LIGHT,400,'start')
    label(56,132,'拍号',19,LIGHT,600,'start')
    for t in range(6,14):
        label(cx(t),132,t,22,INK if t in (6,10,13) else LIGHT,700)
    for route,y,color,pale,heading,note in (
            ('U',151,GREEN,'#d9f2eb','U　上道口第 6 拍改判','丙在入口多等一拍。第 13 拍，只有第 2 格托住销子。'),
            ('S',415,RED,'#fbe6df','S　第 6 拍照常让乙','第 12 拍压头仍能改判。下一拍，三只脚同时落空。')):
        box(28,y,1044,248,'#ffffff',14)
        box(45,y+14,5,26,color,2)
        label(63,y+36,heading,23,color,700,'start')
        label(1043,y+35,note,19,LIGHT,500,'end')
        box(46,y+56,1004,1,LINE)
        box(46,y+153,1004,40,'#f2f6f7',5)
        box(cx(13)-48,y+64,96,172,pale,9)
        for i,name in enumerate(('上道口放行','乙过下道口','丙珠所在格','承托脚格号')):
            label(55,y+87+i*46,name,19,LIGHT,500,'start')
        pos = 18
        for t in range(14):
            r = data[route,t]
            x = cx(t)
            c = int(r['c'])
            assert c & (1 << pos)
            at_gate = pos == 0 and r['stop']=='1'
            if t >= 6:
                who = '甲' if r['passA']=='1' else '乙' if r['passB']=='1' else '·'
                if r['use']=='1':
                    box(x-40,y+63,80,34,INK,8)
                    label(x,y+87,'改给甲',18,'#ffffff',650)
                else:
                    label(x,y+87,who,21,INK if who!='·' else LIGHT)
                if r['sweep']=='1':
                    label(x,y+133,'挡住丙' if at_gate else '未遇丙',19,OCHRE,700)
                else:
                    label(x,y+133,'·',21,LIGHT)
                label(x,y+179,pos,22,color if t>=10 else INK,750 if t>=10 else 500)
                pads = [str(p) for p in (2,8,16) if int(r['contact']) & (1 << p)]
                text = '垫条' if t<7 else '、'.join(pads) or '空'
                if t==13:
                    box(x-39,y+201,78,34,color,7)
                label(x,y+225,text,20,'#ffffff' if t==13 else INK,700 if t==13 else 500)
            if not at_gate:
                assert not c & (1 << ((pos+1)%28))
                pos = (pos+1)%28
    label(38,694,'· 表示该拍没有相应通行。第 7 拍起，丙环第 2、8、16 格中只要有一格有珠，就能托住尚未落下的销子。',18,LIGHT,400,'start')
    lines.extend(('</g>', '</svg>'))
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    sys.stdout.write(draw())
