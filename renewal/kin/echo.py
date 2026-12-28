"""Two real outputs with opposite affinities. Layout ordering is checked, not assumed."""
import json
import sys

from . import meetings, oracle as o, world as w, readout as rr, graphs as g, six
from .plate import Plate,TEAL,INK,GRAY,LINE,ORANGE,AZURE
from .surface import require

COMMON=((0,1),(0,2),(1,2),(2,3),(3,4),(4,5),(4,6),(5,6))
LAYOUT=((-196,-58),(-196,88),(-87,18),(0,-58),(87,18),(196,-58),(196,88))
LEFT=('AC','AH','AF','EF','DF','BD','DG')
RIGHT=('AC','AB','AD','DH','FH','EF','BF')


def figure():
    data=json.loads((w.HERE/'routes.json').read_text())['items']
    proof=next(p for p in six.result()['pairs'] if p['left']=='08-1-NA')
    possibilities=proof['best']
    left,right=proof['a'],proof['b']
    third,=set(possibilities)-{left,right}
    expected=[[22,21],[21,22],[19,19]]
    require([possibilities[k] for k in (left,right,third)]==expected,'scores')
    def audit(labels,miss,arm,key):
        v=next(q for q in data if q['id']=='08-1-N'+arm)
        require(set(labels)==set(v['expr'].split()) and v['kind']==key and v['original']==22,'real output')
        edges=meetings.meet(labels)
        require(set(edges)==set(COMMON)|{miss} and o.tag(g.parse(labels,alphabet))==key,'layout')
        require(meetings.code(COMMON)==proof['result'],'common code')
    alphabet='ABCDEFGH'
    audit(LEFT,(2,4),'A',left)
    audit(RIGHT,(1,6),'B',right)
    d=Plate(1240,800,'只漏掉一次相遇，两个相反的来历重叠了',
            '原图与重接两位排线者各得 22 分。左图略去 AF 与 DF 的相遇，右图略去 AB 与 BF 的相遇，剩下相同的八条无名关系。')
    d.text(40,52,'一次漏记，两个相反的来历',36,700)
    d.text(1200,48,'第 8 块地    /    种子 1',18,600,GRAY,'end')
    d.text(40,92,'把旧线路画成点。两条线曾在同一站相遇，就连起来。橙线是观察者事后拿掉的一次相遇。',21,400,GRAY)
    def graph(x,y,names=None,extra=None,color=INK):
        p=[(x+dx,y+dy) for dx,dy in LAYOUT]
        for i,j in COMMON:
            d.line(*p[i],*p[j],color,4)
        if extra:
            u,v=extra
            d.line(*p[u],*p[v],ORANGE,5)
        for i,coords in enumerate(p):
            if names:
                d.dot(*coords,24,'white',ORANGE if i in extra else color,3)
                d.text(coords[0],coords[1]+6,names[i],17,700,INK,'middle')
            else:
                d.dot(*coords,11,TEAL)
    for x,color,title,names,extra,caption in [
        (40,TEAL,'A   保留原关系',LEFT,(2,4),'抹去 AF 和 DF 在 F 的相遇'),
        (632,AZURE,'B   逐站保度重接',RIGHT,(1,6),'抹去 AB 和 BF 在 B 的相遇')]:
        d.box(x,123,568,337,'white',16,LINE)
        d.text(x+28,166,title,23,650,color)
        d.text(x+539,165,'当时得分  22',18,600,GRAY,'end')
        graph(x+284,282,names,extra,color)
        d.text(x+284,433,caption,19,650,ORANGE,'middle')
    d.box(40,481,568,268,'white',16,LINE)
    d.text(68,526,'擦掉线名，两个记录逐边相同',22,650)
    graph(324,625)
    d.text(655,525,'同一份残图，三种合法的原物',24,650)
    d.text(655,566,'分别在两边重新安装可得的最高分',17,400,GRAY)
    for x,t in ((1002,'A'),(1135,'B')):
        d.text(x,565,t,19,700,GRAY,'middle')
    for i,(name,c) in enumerate([('实际造出的 A',TEAL),('实际造出的 B',AZURE),('另一种可能的原物',GRAY)]):
        y=612+i*51
        d.line(655,y-29,1195,y-29,LINE)
        d.text(655,y,name,19,600,c)
        for j,x in enumerate([1002,1135]):
            d.text(x,y,str(expected[i][j]),24,700,c if j==i else INK,'middle')
    d.text(40,784,'下方的漏记由观察者构造。实际接班的访客拿到完整实物。第三种形状没有在这两次排线中出现。',17,400,GRAY)
    return d.finish()


if __name__=='__main__':
    rr.write_files({'echo.svg':figure()},'--write' in sys.argv)
