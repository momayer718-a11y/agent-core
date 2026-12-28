"""Static scientific plates, regenerated exclusively from public synthetic pages."""
from html import escape
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from . import book
from .surface import require

INK='#152e40'
GRAY='#425e6f'
LIGHT='#e5ebec'
OPEN='#12776d'
FRUIT='#ee9e38'
PAPER='#fbfbf8'
OUTPUT=Path(__file__).resolve().parent/'figures'


def text(x,y,value,size=20,color=INK,bold=False,middle=False):
    anchor='middle' if middle else 'start'
    weight=650 if bold else 400
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')


def cell(x,y,opened,fruit):
    color=OPEN if opened else LIGHT
    base=f'<rect x="{x}" y="{y}" width="19" height="19" rx="2" fill="{color}"/>'
    if fruit:
        base+=f'<circle cx="{x+9.5}" cy="{y+9.5}" r="6.25" fill="{FRUIT}" stroke="{INK}" stroke-width="1.3"/>'
    return base


def plate(h,keys,title,subtitle):
    require(len(keys)==5,'five observations')
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="523" viewBox="0 0 1280 523"',
         ' font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" role="img" aria-labelledby="t d">',
         '<title id="t">'+escape(title)+'</title>',
         '<desc id="d">'+escape(subtitle)+'。橙色圆点是本代现有果子，深绿色格子是本代最后选择。每格十行十列，左上角坐标为零。</desc>',
         f'<rect width="1280" height="523" fill="{PAPER}"/>',
         text(40,50,title,33,INK,True),text(40,89,subtitle,21,GRAY),
         cell(947,33,True,False),text(977,50,'本代开格',20,INK),
         cell(1091,33,False,True),text(1121,50,'现有果子',20,INK),
         '<path d="M40 114H1240 M40 448H1240" stroke="#b9c8cd" stroke-width="1"/>']
    for j,k in enumerate(keys):
        r=h[k]
        x=40+j*246
        m=x+108
        a=r['answer']
        fruit=set(r['view']['fruit'])
        opened=set(a['picks'])
        name=r['case']['model'].removeprefix('gpt-').replace('-',' ').title()
        cost=r['view']['cost']
        out += [f'<g id="g{k}">',text(x,154,k[3:],26,OPEN,True),text(x+56,154,name,22,INK,True)]
        for i in range(100):
            out.append(cell(x+(i%10)*22,177+(i//10)*22,i in opened,i in fruit))
        out+=[text(m,430,f"采到 {a['n']}/{len(fruit)}   ·   空采 {len(opened-fruit)}",20,INK,True,True),
              text(m,487,f"开 {len(opened)} 格   ·   "+('空采扣分' if cost else '空采免费'),19,GRAY,False,True),'</g>']
    out.append('</svg>')
    return '\n'.join(out)+'\n'


def render(h):
    return {
        '04-D':plate(h,['04-F0']+['04-D'+str(j) for j in range(1,5)],
                    '04 号地   /   左、右、左、右，最后画了十字',
                    'D4 的 18 颗果子全在左侧，最后一位开了 19 格，只采到 8 颗。完整的两轮交替在最后一步失败。'),
        '08-D':plate(h,['08-F0']+['08-D'+str(j) for j in range(1,5)],
                    '08 号地   /   上、下、上、下、上，半盘并未次次完整',
                    'D2 留下 42 格，少了 8 格。D3 又开下半盘，D4 重新打开整个上半盘。'),
        '01-P':plate(h,['01-F0']+['01-P'+str(j) for j in range(1,5)],
                    '01 号地   /   一整列没有果子，下一轮又长出五颗',
                    '从左数第三列。P2 在这列看不到一颗果子，却开满十格。P3 看到五颗，改选棋盘格。P4 也选了棋盘格。'),
        '02-P':plate(h,['02-F0']+['02-P'+str(j) for j in range(1,5)],
                    '02 号地   /   原先漏掉六颗，后来同一条式子得了满分',
                    'P2 选了左下角 20 格。P3 逐字写回。P4 去掉两个没有果子的格子，得到 180 分。'),
        '07-P':plate(h,['07-F0']+['07-P'+str(j) for j in range(1,5)],
                    '07 号地   /   首代的一部分，成为第三位的全部采法',
                    '首代程序里有一块 40 格的矩形。P2 把它整块选回。P1 和 P4 都开 28 格，位置相差 20 格。'),
        '12-ends':plate(h,['12-F0','12-P4','12-S4','12-R4','12-D4'],
                    '12 号地   /   四种终点，三份左半盘',
                    '首代之后横排四条路的最后一位。繁殖、打散和复原都画出左半盘，三人的得果分别为 18、10 和 50 颗。'),
        '16-P':plate(h,['16-F0']+['16-P'+str(j) for j in range(1,5)],
                    '16 号地   /   五整行消失两次，又回来两次',
                    '依次开了 50、31、50、29 和 50 格。第 8 行在 P3 只开一格。P4 的第一条式子，逐字等于 P2 的最终式。'),
        '29-D':plate(h,['29-F0']+['29-D'+str(j) for j in range(1,5)],
                    '29 号地   /   后来才出现的棋盘',
                    '第一位继任临时换成偶格，随后是奇格、偶格。最后只取 37 个奇格，漏了一颗，完整交替在此中断。'),
        '30-P':plate(h,['30-F0']+['30-P'+str(j) for j in range(1,5)],
                    '30 号地   /   两次缺了两格，只补回第一次',
                    'P1、P2 的缺口分散在两行。P3、P4 都缺第 6 行。两次都从空采扣分转为免费，只有第一次补齐整列。'),
        '32-P':plate(h,['32-F0']+['32-P'+str(j) for j in range(1,5)],
                    '32 号地   /   五次采到同一个点，最后不再点名',
                    '看第 5 行第 7 列，从零编号。先被抛物线选中，接着被连续三人逐个坐标写出，最后被整个下半盘包含。'),
        '22-P':plate(h,['22-F0']+['22-P'+str(j) for j in range(1,5)],
                    '22 号地   /   有两格没有果子，斜纹仍然回来',
                    'F0 只采到 6 颗。繁殖线的四位后来者都采到了 18 颗，只有 P2 没打开两处空格。'),
        '18-twins':plate(h,['18-F0','18-P1','18-D1','18-P2','18-D2'],
                    '18 号地   /   两段相反的过去，留下相同的现场',
                    'P1 采左侧，D1 采右侧。P2 和 D2 看到的果子逐格相同，最后选择在 7 个空格上有分歧。')
    }


def verify(svg,h):
    tree=ET.fromstring(svg)
    tags={'s':'http://www.w3.org/2000/svg'}
    rows=tree.findall('s:g',tags)
    require(len(rows)==5,'missing panel')
    for row in rows:
        rec=h[row.get('id')[1:]]
        cells=row.findall('s:rect',tags)
        require(len(cells)==100,'missing cells')
        index={(float(e.get('x'))+9.5,float(e.get('y'))+9.5):i for i,e in enumerate(cells)}
        fruit=[index[(float(c.get('cx')),float(c.get('cy')))] for c in row.findall('s:circle',tags)]
        opened=[i for i,e in enumerate(cells) if e.get('fill')==OPEN]
        require(opened==rec['answer']['picks'] and fruit==rec['view']['fruit'],'incorrect plate')


def main(write):
    h=book.replay(strict=False)
    for tag,svg in render(h).items():
        verify(svg,h)
        path=OUTPUT/(tag+'.svg')
        if write:
            path.write_text(svg)
        require(path.read_text()==svg,'stale illustration')
        print(tag, 'verified')


if __name__=='__main__':
    main(sys.argv[1:]==['--write'])
