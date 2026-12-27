"""A static, exact-interval diagram. Open endpoints and ties are in MIX.md."""
from fractions import Fraction as Q
import json
import sys

from ..plate import Plate,TEAL,ORANGE,GRAY,INK,LINE,VOID
from . import optimum as opt, world as w
from .surface import require


def diagram():
    z=json.loads((w.HERE/'mixtures.json').read_text())
    title='关系留得更多，两边也可能重新一样'
    d=Plate(1240,836,title,'六件素材的最优动作从只有边缘总数到保留全部前后关系，均出现先分开后重叠。发现例在四种混合权重下依次为分开、一样、分开、各偏自己的来源。')
    d.text(42,54,title,35,700)
    d.text(1198,52,'规则推演    /    不限容量',18,550,GRAY,'end')
    d.text(42,96,'每行每列总量不动。左端表示前后完全独立，右端表示恢复原始对应。每一点都让两边各自收最多的货。',19,400,GRAY)
    labels=[('可有同形',VOID),('必然不同，未必各偏自己',ORANGE),('必然各偏自己',TEAL)]
    for left,(t,c) in zip([48,309,736],labels):
        d.box(left,130,28,17,c,3)
        d.text(left+39,145,t,18,550)
    origin=174
    span=984
    for i in range(6):
        x=origin+span*i/5
        d.line(x,202,x,485,LINE)
        d.text(x,191,str(i*20)+'%',16,500,GRAY,'middle')
    for i,key in enumerate(('1','6','7','8','9','10')):
        y=211+46*i
        record=z[key]
        d.text(46,y+21,'发现例' if i==0 else '素材 '+key,19,550)
        d.box(origin,y,span,27,VOID)
        require(len(record['split'])>=2,'expected split and overlap')
        for k,col in [('split',ORANGE),('both',TEAL)]:
            for a,b,_,__ in record[k]:
                x=origin+float(Q(a))*span
                wide=float(Q(b)-Q(a))*span
                if wide>0:
                    d.box(x,y,wide,27,col)
    d.text(42,514,'色带表示区间内部。每个并列转折点是否属于区间，见精确表。下方只取发现例的四个位置。',17,400,GRAY)
    d.box(42,539,1155,236,'white',14,LINE)
    d.text(66,582,'原表权重',18,600,GRAY)
    d.text(66,631,'A 最优形状',18,600)
    d.text(66,672,'B 最优形状',18,600)
    d.text(66,735,'此时的关系',18,600,GRAY)
    d.line(66,695,1172,695,LINE)
    cases=[(25,'分开'),(40,'重新相同'),(55,'又分开'),(65,'都偏向原侧')]
    for j,(pct,caption) in enumerate(cases):
        x=327+j*241
        row,=[t for t in z['1']['rows'] if Q(t['start'])<Q(pct,100)<Q(t['end'])]
        require(row['split']==(pct!=40) and row['both']==(pct==65),'sample')
        col=TEAL if row['both'] else ORANGE if row['split'] else GRAY
        d.text(x,582,str(pct)+'%',20,650,col,'middle')
        for y,shapes in zip([631,672],row['forms']):
            require(len(shapes)==1,'tied example')
            d.text(x,y,shapes[0].replace('+',' + '),21,600,INK,'middle')
        d.text(x,735,caption,19,650,col,'middle')
    d.text(42,811,'数字表示各口接了几类货，名字已去掉。这里连续改变的是两张表的混合权重，不是来访者做过的试验。',17,400,GRAY)
    return d.finish()


if __name__=='__main__':
    opt.write_files({'fade.svg':diagram()},'--write' in sys.argv)
