"""Illustrate a measured pair of different partitions with identical impressions and actions."""
import sys
from . import world as w, pages, theory, plates as art
from .surface import require


def picture(h1,h2):
    keys=('02-RA','02-RB')
    before=[w.decode(k,h1[k]) for k in keys]
    after=[w.decode(k,h2[k]) for k in keys]
    contacts=h2[keys[0]]['view']['contacts']
    def with_l(z):
        letters=w.displayed(2,2,z)
        return letters if 'L' in letters else ''.join(c for c in w.ABC[2] if c not in letters)
    left=[with_l(z) for z in before]
    scores=[theory.agreement(x,y) for x,y in zip(before,after,strict=True)]
    require(left==['LMQSU','LNRSV'] and after==[before[0],before[0]] and
            scores==[45,21] and contacts==['LS','MU','NR','PT'],'different records')
    for k in keys:
        require(w.print_edges(w.outcome(2,h1[k]),w.layout(2)['names'][2])==contacts and
                h2[k]['view']==h2[keys[0]]['view'] and h2[k]['info']['end']=='LSMUQ' and
                h2[k]['answer']['score']==24,'different panel or action')
    p=art.Plate(631,'两段不同的过去，留下完全相同的清单',
                '第 2 号 A 和 B 两份不同的第一代交件，四对接触完全一致。第二代两位都写 LSMUQ，各自拿满分。')
    p.txt(42,102,'第 2 号 · 用第二班的字母对齐十件。圆和方分别标出两组，含 L 的一组始终画成圆。',20,art.MID)
    p.rule(128)
    def line(y,side=None,links=True):
        for i,edge in enumerate(contacts):
            x=263+i*126
            if links:
                p.join(x,y,*edge,side)
            else:
                for j,ch in enumerate(edge):
                    p.dot(x+59*j,y,ch,ch in side)
        for j,ch in enumerate('QV'):
            p.dot(778+j*59,y,ch,None if side is None else ch in side)
    for j in range(2):
        y=182+70*j
        p.txt(42,y+8,'前人 '+keys[j],22,art.INK,'start',600)
        line(y,left[j])
        p.txt(1076,y+8,left[j],24,art.MID,'end',550)
    p.rule(303)
    p.txt(42,365,'后人眼前',22,art.INK,'start',600)
    line(357)
    p.txt(1076,365,'6 种满分解',22,art.MID,'end')
    p.rule(410)
    p.txt(42,475,'两人都交',22,art.INK,'start',600)
    line(467,left[0],False)
    p.txt(1076,461,'LSMUQ',24,art.INK,'end',600)
    p.txt(1076,492,'各得 24 分',20,art.MID,'end')
    p.rule(525)
    p.txt(42,573,'对照各自的过去',22,art.INK,'start',600)
    for j in range(2):
        x=260+j*408
        p.txt(x,576,keys[j]+'    '+str(scores[j])+' / 45',27,art.TEAL if j==0 else art.AMBER,'start',640)
        p.txt(x,606,['所有同组判断一致','有 24 对判断相反'][j],18,art.MID)
    return p.end()


def files(h1,h2):
    return {'collision.svg':picture(h1,h2)}


if __name__=='__main__':
    theory.save(files(pages.replay(1),pages.replay(2,strict='--partial' not in sys.argv)),'--write' in sys.argv)
