"""One retained and two bare observations of the same literal answer, with its payoffs."""
from html import escape
from itertools import combinations
import sys
from . import check, pages, readout as rd, world as w, figure as fig, symmetry
from .surface import require


def table(h,k):
    a=rd.describe('05-MO',h['05-MO'])
    require((a['raw'],a['score'],a['edge'],a['zone'])==('03589 27',26,'23','01459'),'parent')
    keys=['05-RFN','05-MFV','05-MOV','05-MON']
    readers=[rd.describe(i,k[i]) for i in keys]
    views=[k[i]['view'] for i in keys]
    require([r['raw'] for r in readers]==['AHJKE']*3+['ABCDE'] and
            [r['zone'] for r in readers[:3]]==[a['zone']]*3 and
            [r['score'] for r in readers]==[26,26,27,24] and
            [r['tested'] for r in readers]==[3,1,7,1] and
            len({r['model'] for r in readers})==1,'actual choices')
    absent,added=views[0],views[2]
    require(views[1]==views[3]==absent and absent==w.next_view(
        dict(red=['AH','BD','EF','JK'],blue=['AK','BD','HJ'])) and
        added==dict(absent,blue=['AK','BD','CG','HJ']),'wire')
    results=[]
    for view in (absent,added):
        def score(z):
            return check.independent(z,view)['score']
        all_scores={'A'+''.join(t):score('A'+''.join(t)) for t in combinations(view['letters'][1:],4)}
        peak=max(all_scores.values())
        best=sorted(z for z,q in all_scores.items() if q==peak)
        values={x:score('AHJK'+x) for x in 'B C D E F G'.split()}
        require(peak==27 and {z for z in best}=={''.join(sorted('AHJK'+x)) for x,q in
                values.items() if q==peak},'all maxima')
        results.append(values)
    require(results==[{'B':25,'C':27,'D':25,'E':26,'F':26,'G':27},
                      {'B':26,'C':27,'D':26,'E':27,'F':27,'G':27}],'scores')
    return results


def picture(h,k):
    values=table(h,k)
    bg,fg,muted,new,blue,red=fig.BG,fig.DARK,fig.GREY,fig.NEW,fig.BLUE,fig.RED
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="655" viewBox="0 0 1200 655" role="img" aria-labelledby="title desc">',
         '<title id="title">第 5 组，同一分组的得分为什么改变</title>',
         '<desc id="desc">三位新人都交了 AHJKE。分区始终切断红线 EF，CG 则完全位于另一区。没有 CG 时得 26 分，加线后得 27 分。两张图的最高分都是 27。</desc>',
         f'<rect width="1200" height="655" fill="{bg}"/>']
    def text(x,y,s,sz=21,color=fg,bold=False,anchor='start',mono=False):
        font='Menlo, Consolas, monospace' if mono else fig.FONT
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" font-size="{sz}" '
                   f'font-weight="{600 if bold else 400}" text-anchor="{anchor}">{escape(str(s))}</text>')
    def line(path,c,width=5,dash=False):
        tail=' stroke-dasharray="9 9"' if dash else ''
        out.append(f'<path d="{path}" stroke="{c}" stroke-linecap="round" stroke-width="{width}" fill="none"{tail}/>')
    text(45,50,'同一份 AHJKE，多一条线就从落后一分变成并列第一',32,bold=True)
    text(46,91,'第 5 组   /   三位新人的实际交件   /   上下各为一区',20,muted)
    for x,label,c in ((693,'红线',red),(826,'蓝线',blue),(960,'新接的蓝线',new)):
        line(f'M{x} 83 h43',c,5,c==new)
        text(x+54,91,label,20)
    line('M46 116 H1154 M600 138 V524 M46 547 H1154','#BECACD',1.5)
    for side in (0,1):
        start=46+586*side
        text(start,165,['没有 CG','接入 CG'][side],25,bold=True)
        text(start+515,165,str(values[side]['E'])+' / 27 分',26,new if side else fg,True,'end')
        pos={a:(start+49+104*i,y) for word,y in [('AHJKE',240),('BDCGF',393)] for i,a in enumerate(word)}
        for y,c in [(200,'#DCEDEB'),(353,'#E7ECF0')]:
            out.append(f'<rect x="{start}" y="{y}" width="515" height="80" rx="18" fill="{c}"/>')
        for edge,c in [('AH',red),('JK',red),('HJ',blue),('EF',red),('AK',blue),('BD',blue),('BD',red),('CG',new)]:
            if edge=='CG' and not side:
                continue
            (x,y),(a,b)=(pos[u] for u in edge)
            if edge=='AK':
                arm=f'C{x} 355 {a} 355 {a} {b}'
            elif edge=='BD':
                bend=y+(-31 if c==red else 31)
                arm=f'C{x+28} {bend} {a-28} {bend} {a} {b}'
            else:
                arm=f'L{a} {b}'
            line(f'M{x} {y} '+arm,c,6 if c==new else 5,c==new)
        for node,(x,y) in pos.items():
            hot=side and node in 'CG'
            col=new if hot else fg
            out.append(f'<circle cx="{x}" cy="{y}" r="22" stroke="{col}" fill="{new if hot else bg}" stroke-width="2"/>')
            text(x,y+8,node,23,bg if hot else fg,True,'middle',True)
        text(start+376,325,'跨区',17,red)
        text(start,477,['05-RFN 和 05-MFV','05-MOV'][side],21,muted,True,mono=True)
        text(start,517,['EF 跨区，保住七条里的六条。','EF 仍跨区，CG 在同区，保住七条。'][side],22)
    text(46,593,'留下 A H J K，第五件可以怎么选',23,bold=True)
    text(47,630,'列出全部最高分的选择',19,muted)
    for x,j in [(550,0),(852,1)]:
        text(x,592,['没有 CG','接入 CG'][j],18,muted)
        text(x,631,'、'.join(q for q,v in values[j].items() if v==27),25,new if j else fg,True)
    return '\n'.join(out+['</svg>',''])


def files(h,k):
    return {'same-answer.svg':picture(h,k)}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2,False)),'--write' in sys.argv)
