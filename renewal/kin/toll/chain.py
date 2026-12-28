"""Static scientific diagram of the opposed seed 13 answers, using the two actual contact lists."""
import sys

from . import authorship, pages, plates as art, theory, world as w
from .surface import require
from .yesterday import digits


def picture(a,b,c):
    identifiers=('13-KA','13-KB')
    records=[authorship.find(key,a,b) for key in identifiers]
    root=records[0]
    l=w.layout(13)
    def letters(contacts):
        return w.print_edges(contacts,l['names'][3])
    first=letters(root['M'])
    second=letters(root['N'])
    beginnings=[digits(13,root[k]) for k in ('x','y')]
    answers=[]
    for k,r in zip(identifiers,records,strict=True):
        require(all(r[t]==root[t] for t in ('x','y','M','N')) and r['category']=='later'
                and r['common']==(root['y'],) and not r['precise'],'different histories')
        v=c[k+'P']
        require(v['answer']['score']==24 and v['view']['contacts']==second,'not observed')
        z=w.decode(k+'P',v)
        answers.append((digits(13,z),theory.agreement(z,root['y'])))
    require(first==['04','13','57','69'] and second==['02','13','45','68'] and
            beginnings==['02469','02457'] and answers==[('02457',45),('01239',21)],'wrong cuts')
    order='2045713968'
    positions={digit:x for digit,x in zip(order,(259,320,381,442,503,596,657,747,808,869),strict=True)}
    p=art.Plate(748,'合看两张清单，唯一能拼出的分组来自第二代',
                '第 13 号 K 的两条路线。第一代分组 02469，第二代 02457。两张清单合起来，'
                '五件连成 2、0、4、5、7。第三代两位只看第二张。A 选择了这个分组，B 选择 01239。')
    p.txt(42,101,'用第三代的编号对齐十件。每行含 0 的一组画成圆，另一组画成方。实线和虚线代表两次接触。',20,art.MID)
    p.rule(127)
    def edge(pair,y,i):
        u,v=sorted(positions[ch] for ch in pair)
        require(v-u==61,'nonadjacent edge')
        dash=' stroke-dasharray="6 4"' if i==1 else ''
        color=art.AMBER if i==1 else art.TEAL
        p.svg.append(f'<path d="M{u} {y}H{v}" stroke="{color}" stroke-width="4"{dash}/>')
    def panel(y,cut,which):
        for i,group in enumerate((first,second),1):
            if i in which:
                for pair in group:
                    off=(2*i-3)*5 if len(which)>1 and pair=='13' else 0
                    edge(pair,y+off,i)
        for ch,x in positions.items():
            p.dot(x,y,ch,ch in cut,18)
    for j,cut in enumerate(beginnings):
        y=182+91*j
        p.txt(42,y-4,('第一代','第二代')[j]+'交件',22,art.INK,'start',630)
        p.txt(42,y+26,('虚线为第一张','实线为第二张')[j],18,art.MID)
        panel(y,cut,(j+1,))
        p.txt(1077,y+8,cut,26,art.INK,'end',600)
    p.rule(327)
    p.txt(42,385,'观察者合看',22,art.INK,'start',630)
    panel(377,beginnings[1],(1,2))
    p.txt(1077,385,'唯一解',22,art.TEAL,'end',630)
    p.txt(259,433,'2、0、4、5、7 必须在同一组，正好占满五个位置。',21,art.MID)
    p.rule(461)
    p.txt(42,503,'第三代同样只见第二张，以下两份都拿到 24 分。',21,art.INK)
    p.txt(1078,503,'和第二代比较',18,art.MID,'end')
    for j,(cut,agree) in enumerate(answers):
        y=558+80*j
        p.txt(42,y+7,identifiers[j]+'P',22,art.INK,'start',630)
        panel(y,cut,(2,))
        p.txt(1077,y+8,f'{agree} / 45',26,art.TEAL if j==0 else art.AMBER,'end',620)
    p.rule(683)
    p.txt(42,723,'两人都保全实线的四对。只有 A 也保全前一张清单里的四对。',21,art.INK)
    return p.end()


def files(h1,h2,h3):
    return {'chain.svg':picture(h1,h2,h3)}


if __name__=='__main__':
    theory.save(files(pages.replay(1),pages.replay(2),
                      pages.replay(3,strict='--partial' not in sys.argv)),'--write' in sys.argv)
