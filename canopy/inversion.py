"""Comparison of two real openings. Supports and outcomes are checked separately."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from atlas.crops import NS,BLUE,WARN,BASE
from loam import book as first
from loam.figures import text,INK,OPEN,PAPER,GRAY,FRUIT
from loam.surface import require
from . import book,world

HERE=Path(__file__).resolve().parent
OUT=HERE/'figures'/'inversion.svg'


def get():
    raw=first.path('22-F0').read_bytes()
    require(sha256(raw).hexdigest()==world.DIGEST,'wrong starting sheet')
    info=json.loads(raw.decode().split('```json\n')[-1].split('\n```')[0])
    return first.derive('22-F0',info,{}),book.replay(strict=False)['06-E']


def picture(left,right):
    f,h,e=world.source()
    for row,hits in [(left,h),(right,e)]:
        require(set(row['answer']['picks'])==f and f&set(row['view']['fruit'])==hits,'not inverse')
    intro='两位都选中相同的 20 格。这 20 格的得失却全部倒转。'
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1110" height="642" viewBox="0 0 1110 642" '
         'font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
         'role="img" aria-labelledby="t d">',
         '<title id="t">同一条斜纹，完全相反的收获</title>',
         f'<desc id="d">{intro}左为最初 22 号，右为 06-E，绿色是开格，橙点是作物。下方按编号展开。</desc>',
         f'<rect width="1110" height="642" fill="{PAPER}"/>',
         text(36,52,'同一条斜纹，完全相反的收获',31,INK,True),
         text(37,88,intro,19,GRAY),
         f'<rect x="804" y="35" width="20" height="20" fill="{OPEN}"/>',
         text(834,52,'实际开格',17,INK,True),
         f'<circle cx="961" cy="45" r="8" fill="{FRUIT}" stroke="{INK}"/>',
         text(981,52,'眼前果子',17,INK,True),
         '<path d="M36 112H1074 M36 411H1074" stroke="#bdcdcf"/>']
    for j,(name,row) in enumerate([('22-F0',left),('06-E',right)]):
        x=36+534*j
        picks=set(row['answer']['picks'])
        fruit=set(row['view']['fruit'])
        n=len(picks&fruit)
        out.append(f'<g id="open-{name}" transform="translate({x} 143)">')
        for p in range(100):
            a,b=p%10*24,p//10*24
            color=OPEN if p in picks else BASE
            out.append(f'<rect x="{a}" y="{b}" width="22" height="22" fill="{color}"/>')
            if p in fruit:
                out.append(f'<circle cx="{a+11}" cy="{b+11}" r="6.2" fill="{FRUIT}" stroke="{INK}"/>')
        out+=['</g>',text(x+265,168,['最先开格    22-F0','只留采空处    06-E'][j],21,BLUE,True),
              text(x+265,203,row['info']['end'],17,INK),
              text(x+265,263,f"得 {row['answer']['score']} 分",30,OPEN,True),
              text(x+265,310,f'采到 {n} 颗    采空 {20-n} 格',18,INK,True),
              text(x+265,348,f'另有 {18-n} 颗在选区外，未采',17,GRAY)]
    out.extend([text(36,447,'只看两人都开的 20 格',20,INK,True),
                text(311,446,'按 10y+x 排列，每一列上下一中一空。每果得 10 分，每空格扣 1 分。',17,GRAY)])
    for j,label in enumerate(['22-F0','06-E']):
        out.append(text(36,524+40*j,label,18,BLUE,True))
    for j,p in enumerate(sorted(f)):
        x=127+48*j
        out.append(text(x+20,485,f'{p:02d}',16,GRAY,False,True))
        for i,hits in enumerate([h,e]):
            y=500+i*40
            hit=p in hits
            out.extend([f'<rect x="{x}" y="{y}" width="40" height="33" rx="4" '
                        f'fill="{OPEN if hit else "#f7e7df"}"/>',
                        text(x+20,y+23,'+10' if hit else '−1',16,PAPER if hit else WARN,True,True)])
    out.extend([text(36,615,'观察者放置 14 颗果子到原来的空格，另补 4 颗。06-E 独立选择，没有看到上一幅图。',17,GRAY),
                '</svg>',''])
    return '\n'.join(out)


def verify(svg,records):
    root=ET.fromstring(svg)
    tiles=root.findall(NS+'g')
    require(len(tiles)==2,'missing figure')
    for tile,row in zip(tiles,records,strict=True):
        rects=tile.findall(NS+'rect')
        require(len(rects)==100,'missing square')
        sel=[i for i,t in enumerate(rects) if t.get('fill')==OPEN]
        require(all((int(t.get('x')),int(t.get('y')))==(i%10*24,i//10*24)
                    for i,t in enumerate(rects)),'wrong square')
        require(sel==row['answer']['picks'],'wrong opening')
        dots=[(int(t.get('cx')),int(t.get('cy'))) for t in tile.findall(NS+'circle')]
        require(dots==[(p%10*24+11,p//10*24+11) for p in row['view']['fruit']],'wrong crop')
    ledger=[t.text for t in root.findall(NS+'text') if t.text in ('+10','−1')]
    require(len(ledger)==40,'missing score')
    for j,row in enumerate(records):
        xs=[int(t.replace('−','-')) for t in ledger[j::2]]
        require(sum(xs)==row['answer']['score'] and
                xs==[10 if p in row['view']['fruit'] else -1 for p in row['answer']['picks']],'wrong ledger')


if __name__=='__main__':
    data=get()
    body=picture(*data)
    verify(body,data)
    if '--write' in sys.argv:
        OUT.write_text(body)
    require(OUT.read_text()==body,'different image')
    verify(OUT.read_text(),data)
    print('verified 200 squares, 36 fruit, 40 individual payoffs')
