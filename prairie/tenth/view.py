"""The example with no increase for either cart, drawn from the full trace."""
from world import read, ROOT
import sys


def artwork():
    rows=[r for r in read('trace.csv') if r['seed']=='1389118']
    arms=[[r for r in rows if r['path']==side] for side in ('old','new')]
    assert all(len(a)==120 and a[0]['q5']=='17' for a in arms)
    ink,muted,light='#152934','#465c69','#d9e2e6'
    blue,orange,red,teal='#145c94','#a05313','#a7392e','#11715d'
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="512" viewBox="0 0 900 512" role="img" aria-labelledby="title desc">',
           '<title id="title">一样的甲车补膜次数，重新排开后足以免断</title>',
           '<desc id="desc">一百二十拍中甲车都补十次，乙车从两次变为零次。漏涂同一笔，旧圈第十六至十九拍末没有膜，新圈第十二拍已补回。</desc>',
           '<rect width="900" height="512" fill="#fbfcfd"/>',
           '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
    def text(x,y,value,size=17,fill=ink,anchor='start',weight=400):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{value}</text>')
    def line(x,y,x2,y2,color=light,width=1):
        parts.append(f'<path d="M{x} {y} L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>')
    def mark(x,y,cart):
        if cart==0:
            parts.append(f'<circle cx="{x}" cy="{y}" r="6.5" fill="{blue}"/>')
        else:
            parts.append(f'<rect x="{x-6.5}" y="{y-6.5}" width="13" height="13" fill="{orange}"/>')
    text(28,39,'同样看 120 拍，甲车仍涂 10 笔，乙车少涂 2 笔',24,weight=600)
    text(28,72,'日常补膜时刻，未漏涂。每个标记代表目标边得到一笔。',16,muted)
    for j,c in enumerate('甲乙'):
        mark(710+j*83,66,j)
        text(725+j*83,72,c+'车',16)
    for t in range(0,121,12):
        x=178+5.5*t
        line(x,96,x,196)
        text(x,219,t,15,muted,'middle')
    text(866,219,'拍',15,muted)
    for i,a in enumerate(arms):
        y=118+i*56
        text(28,y+6,['未经绕行','绕行恢复后'][i],18,weight=500)
        line(178,y,838,y,light,2)
        for who,k in enumerate(['nominal_a','nominal_b']):
            dates=[int(v['tick']) for v in a if v[k]=='5']
            assert len(dates)==((10,2),(10,0))[i][who]
            for t in dates:
                mark(178+t*5.5,y,who)
    line(28,244,872,244)
    text(28,281,'让甲车在第 0 拍漏涂，之后逐拍看膜还在不在',23,weight=600)
    text(28,312,'漏涂前都还能撑 17 拍。下图每格代表一拍结束时目标边的状态。',16,muted)
    for t in range(0,21,2):
        text(185+32*t,348,t,15,muted,'middle')
    text(864,348,'拍',15,muted)
    for i,a in enumerate(arms):
        y=372+56*i
        text(28,y+6,['未经绕行','绕行恢复后'][i],18,weight=500)
        for t,v in enumerate(a[:21]):
            live=int(v['remaining'])>0
            paint=v['laid_a']=='5' or v['laid_b']=='5'
            assert live==(i==1 or t not in range(16,20))
            assert paint==(t==(12 if i else 20))
            tint=red if not live else teal if paint else '#c3e5db'
            parts.append(f'<rect x="{171+t*32}" y="{y-15}" width="28" height="30" rx="3" fill="{tint}"/>')
            if paint or not live:
                text(185+32*t,y+6,'补' if paint else '干',17,'#ffffff','middle',600)
    text(28,485,'对照在第 16 拍末断开，第 20 拍补回。经历过绕行的一组在第 12 拍补回，全程没有断。',17,ink)
    return '\n'.join(parts+['</g></svg>','']).encode()


def verify(write=False):
    dest=ROOT/'view.svg'
    raw=artwork()
    if write:
        with dest.open('xb') as f:
            f.write(raw)
    assert dest.read_bytes()==raw


if __name__=='__main__':
    verify(sys.argv[1:]==['--write'])
