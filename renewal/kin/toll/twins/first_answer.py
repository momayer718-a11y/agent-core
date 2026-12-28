"""The two compact ways to complete a group, expressed in successor labels."""
from html import escape
import sys

from . import figure as fig, readout as rd, world as w, pages, symmetry
from .surface import require


def picture(h,k):
    a=rd.describe('17-MF',h['17-MF'])
    b=rd.describe('17-MFV',k['17-MFV'])
    v=k['17-MFV']['view']
    require((a['raw'],a['score'],a['edge'],a['zone'])==('01268 14',24,'12','01678') and
            not a['tested_x'] and a['restored'] and not a['same_own'],'first')
    require(b['raw']=='ABEFK' and b['zone']=='04679' and b['score']==28 and
            v['red']==['AE','BF','DH','GJ'] and v['blue']==['AB','CG','DJ','EF'],'handover')
    def words(row):
        return sorted(rd.render(17,2,z) for z in row['best'])
    require(words(a)==['ABCEF','ABEFK'] and words(b)==['ABEFK'] and
            rd.render(17,2,a['zone'])=='ABCEH','answer sets')
    require(w.handover(2,h)['17-MFN']==dict(red=v['red'],blue=['AB','DJ','EF']),'undo')
    bg,fg,wire=fig.BG,fig.DARK,fig.NEW
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 655" width="1200" height="655" role="img" aria-labelledby="t d">',
         '<title id="t">第 17 组，第一次做出 04679</title>',
         '<desc id="d">左边接线前，四件一环、四件相连、C 和 K 单独。四件环可配 C 或 K。右边接入 CG 后，C 必须与 GJDH 同区。后人选择 ABEFK，前人交的是 ABCEH。</desc>',
         f'<rect width="1200" height="655" fill="{bg}"/>']
    def text(x,y,s,size=20,col=fg,bold=False,align='start',mono=False):
        face='Menlo, Consolas, monospace' if mono else fig.FONT
        out.append(f'<text x="{x}" y="{y}" fill="{col}" font-family="{face}" font-size="{size}" '
                   f'font-weight="{600 if bold else 400}" text-anchor="{align}">{escape(s)}</text>')
    def line(z,color,width,dashed=False):
        style=' stroke-dasharray="9 9"' if dashed else ''
        out.append(f'<path d="{z}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{style}/>')
    text(46,54,'前人没选过的分组，怎样成了唯一满分解',33,bold=True)
    text(47,94,'第 17 组   /   空盘装配的 M   /   两图都用后人的字母',20,fig.GREY)
    for x,label,c in [(705,'红线',fig.RED),(835,'蓝线',fig.BLUE),(968,'新接的蓝线',wire)]:
        line(f'M{x} 86 h42',c,5,c==wire)
        text(x+55,93,label)
    line('M46 119 H1154 M600 148 V533 M46 556 H1154','#BFCDCE',1.5)
    for right in (0,1):
        left=48+583*right
        text(left,166,('接线前   /   两解','接入 CG   /   一解')[right],24,bold=True)
        locations={q:(left+52+101*i,y) for seq,y in [('ABFEK',244),('CGJDH',377)] for i,q in enumerate(seq)}
        if right:
            for y,c in [(202,'#DDEFEA'),(335,'#E5EBEE')]:
                out.append(f'<rect x="{left+2}" y="{y}" width="504" height="84" rx="20" fill="{c}"/>')
        for group,c in [('red',fig.RED),('blue',fig.BLUE)]:
            for e in v[group]:
                if e=='CG' and not right:
                    continue
                (x,y),(x2,y2)=(locations[q] for q in e)
                path=f'M{x} {y} '+(f'C{x} 335 {x2} 335 {x2} {y2}' if e=='AE' else f'L{x2} {y2}')
                line(path,wire if e=='CG' else c,6 if e=='CG' else 5,e=='CG')
        for node,(x,y) in locations.items():
            marked=right and node in 'CG'
            border=wire if marked else fg
            out.append(f'<circle cx="{x}" cy="{y}" r="24" stroke="{border}" stroke-width="2" fill="{wire if marked else bg}"/>')
            text(x,y+8,node,25,bg if marked else fg,True,'middle',True)
        text(left,466,('四件一环，另有四件相连。C、K 单独。','C 和 G 连起后，下方正好凑成五件。')[right],22)
        text(left,504,('环可配 C 或 K，分出 ABCEF 或 ABEFK。','上方的环只能配 K，分出 ABEFK。')[right],22)
    text(48,608,'17-MF',22,fig.GREY,True,mono=True)
    text(152,608,'前人交 ABCEH，接了 CG，得 24 分',22)
    text(631,608,'17-MFV',22,fig.GREY,True,mono=True)
    text(755,608,'后人交 ABEFK，得 28 分',22,wire,True)
    return '\n'.join(out+['</svg>',''])


def files(h,k):
    return {'first-answer.svg':picture(h,k)}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2,False)),'--write' in sys.argv)
