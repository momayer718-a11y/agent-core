"""Two observable histories, with audited grid cells and node placements."""
from html import escape
from xml.etree import ElementTree as ET
import sys

from ..breath import check as old_check, pages as old_pages
from . import minimum,world as w
from .surface import require

INK='#122f3d'
GRAY='#456171'
LINE='#c9d5d8'
PAPER='#f7f8f5'
TEAL='#106d63'
ORANGE='#b84d1d'
AZURE='#255b94'
BOTH='#6b7a88'
VOID='#e3e7e8'


class Plate:
    def __init__(self,width,height,title,desc):
        self.doc=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                  f'viewBox="0 0 {width} {height}" role="img">',
                  f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
                  '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
        self.box(0,0,width,height,PAPER)

    def box(self,x,y,w,h,fill,curve=0,stroke='none'):
        self.doc.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{curve}" '
                        f'fill="{fill}" stroke="{stroke}"/>')

    def text(self,x,y,label,size=18,weight=400,color=INK,anchor='start'):
        self.doc.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                        f'fill="{color}" text-anchor="{anchor}">{escape(str(label))}</text>')

    def dot(self,x,y,r,fill,stroke='none',width=0):
        self.doc.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" '
                        f'stroke="{stroke}" stroke-width="{width}"/>')

    def line(self,x,y,u,v,stroke=LINE,width=1):
        self.doc.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{stroke}" '
                        f'stroke-width="{width}" stroke-linecap="round"/>')

    def finish(self):
        out='\n'.join(self.doc+['</g></svg>'])+'\n'
        root=ET.fromstring(out)
        require(all(node.tag.split('}')[-1] in {'svg','g','rect','circle','line','text','title','desc'}
                    for node in root.iter()),'nonlocal image content')
        return out


def two_pasts():
    h=old_pages.replay()
    record=minimum.proof()
    change=set(record['from_first']+record['from_second'])
    fruit=set().union(*(set(h[q['source']]['view']['fruit']) for q in record['edits']))
    require(not change&fruit and len(change)==28,'not a fruit-free exchange')
    d=Plate(1210,768,'把空格换给另一个人，过去就会反过来',
            '左边两盘是原终局和保持全部果子与使用量的合法反事实。右边是四对共同开格数，按行和列分别表示两端。')
    d.text(40,46,'谁开了那 28 个空格？',34,700)
    d.text(1168,43,'第 5 块地    /    种子 1',18,600,GRAY,'end')
    d.text(40,84,'每人仍开 70 格，U 仍采到原来的 16 颗，Y 仍采到原来的 9 颗。每个位置被打开的次数也一样。',19,400,GRAY)
    d.line(40,108,1170,108)
    expected={}
    for ix,(base,key,header) in enumerate(((70,'actual','真实记录'),(421,'replacement','合法反事实'))):
        masks=[set(old_check.picks(z[key],14)) for z in record['edits']]
        d.text(base,150,header,23,650)
        d.text(base+268,150,'U · Y',15,500,GRAY,'end')
        for i in range(10):
            d.text(base+i*27+12,180,i,14,500,GRAY,'middle')
        for j in range(14):
            d.text(base-12,208+27*j,j,14,500,GRAY,'end')
        d.doc.append(f'<g id="grid-{key}">')
        for i in range(140):
            c,r=i%10,i//10
            at=base+27*c
            y=190+27*r
            mark=(i in masks[0])+2*(i in masks[1])
            color=[VOID,TEAL,ORANGE,BOTH][mark]
            expected[key,i]=color
            d.box(at,y,24,24,color,3)
            if i in fruit:
                d.dot(at+12,y+12,3.4,'white' if mark else INK)
            if i in change:
                d.box(at+4,y+4,16,16,'none',1,'white')
        d.doc.append('</g>')
        d.text(base,598,('原来各自的选择','双方各让出 14 格')[ix],17,500,GRAY)
    d.line(724,137,724,616)
    d.text(761,150,'哪些点相连',23,650)
    d.text(761,183,'共同开到 40 格就相连。',17,400,GRAY)
    for idx,(x,title,color) in enumerate(((760,'真实记录',TEAL),(977,'合法反事实',ORANGE))):
        d.text(x+92,226,title,18,600,color,'middle')
        for j,q in enumerate(('S','T')):
            d.text(x+57+74*j,262,q,17,550,GRAY,'middle')
        for i,name in enumerate('UY'):
            d.text(x,310+66*i,name,17,550,GRAY)
            for j,val in enumerate(record['overlaps'][2*idx+i]):
                left=x+22+74*j
                top=274+66*i
                d.box(left,top,69,61,color if val>=40 else VOID,4)
                d.text(left+34.5,top+40,val,26,650,'white' if val>=40 else GRAY,'middle')
        d.text(x+92,440,'   '.join(record['alternative' if idx else 'original']),22,700,color,'middle')
    d.line(760,470,1168,470)
    d.text(760,515,'各剪掉自己的两条线',22,600)
    d.text(760,555,'剩下 13 条，每一条都相同。',19,500,INK)
    d.text(760,594,'任何一种补法都只对其中一个过去。',17,400,GRAY)
    d.line(40,637,1170,637)
    for x,c,label in ((45,TEAL,'只有 U 开'),(219,ORANGE,'只有 Y 开'),(388,BOTH,'两人都开'),(555,VOID,'两人都没开')):
        d.box(x,662,21,21,c,3)
        d.text(x+31,679,label,17,500)
    d.dot(776,672.5,4,INK)
    d.text(794,679,'至少一盘有果子',17,500)
    d.box(978,662,21,21,INK,3)
    d.box(982,666,13,13,'none',1,'white')
    d.text(1010,679,'交换归属的位置',17,500)
    d.text(40,732,'相比左盘，右盘只改变两人的空格归属。S、T 是另两位未改变选择的访客。反事实由观察者构造。',16,400,GRAY)
    doc=d.finish()
    for node in ET.fromstring(doc).iter():
        if not node.get('id'):
            continue
        key=node.get('id').split('-')[-1]
        pixels=[e for e in node if e.get('width')=='24']
        fruit_idx={((int(e.get('cy'))-202)//27)*10+(int(e.get('cx'))-12-(70 if key=='actual' else 421))//27
                   for e in node if e.tag.endswith('circle')}
        require(len(pixels)==140 and [e.get('fill') for e in pixels]==[expected[key,i] for i in range(140)]
                and len([e for e in node if e.get('width')=='16'])==28 and fruit_idx==fruit,'grid drift')
    return doc


if __name__=='__main__':
    path=w.HERE/'exchange.svg'
    fig=two_pasts()
    if '--write' in sys.argv:
        path.write_text(fig)
    else:
        require(path.read_text()==fig,'different rendering')
