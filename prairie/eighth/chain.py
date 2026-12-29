"""Audit the post hoc regularity and draw the unmodified route from its timed log."""
from collections import Counter
from pathlib import Path
from proof import rows
from world import board
import csv
import sys

ROOT=Path(__file__).resolve().parent


def data(name):
    with (ROOT/name).open() as fp:
        return list(csv.DictReader(fp))


def describe():
    lookup={(int(a['seed']),int(a['heavy']),int(a['light'])):a for a in data("track.csv")
            if a["life"]=="16"}
    totals=Counter()
    boards={}
    for v in rows("visit.csv"):
        if v["life"]!=16:
            continue
        key=v["seed"],v["heavy"],v["light"]
        expected=lookup.pop(key)
        seed,a,b=key
        if seed not in boards:
            boards[seed]=board(seed)
        H,L,T=boards[seed]
        k,x=v["hit"],v["target"]
        log=[[] for _ in range(6)]
        kicks=[]
        for t in range(1,k+v["prefix"]+v["period"]):
            y=(t-1)%6
            here={w for u,w in log[y] if u>=t-16}
            use=bool(here) and b//4==(y+3)%6
            if use:
                kicks.append(t)
                if t==k:
                    assert here=={"H"}
                if t==k+4:
                    assert 'L' in here and all(u<k or w=='H' for u,w in log[y])
                    assert expected["source"]==''.join(sorted(here))
                    assert int(expected["first"])==t and int(expected["edge"])==y
                    totals[expected['source'],v['apart']]+=1
            if t<=k:
                a,i=H[a]
                assert t!=k or i!=x
                if i>=0:
                    log[i].append((t,'H'))
            b,j=(T if use else L)[b]
            if t>=k:
                assert j==((y+2)%6 if use else -1)
            if j>=0:
                log[j].append((t,'L'))
        assert kicks==list(range(k,k+v["prefix"]+v["period"],4))
        assert v["hits"]==1 and v["period"]==12 and v["one"]==v["stop"]==v["ban"]==9
    assert not lookup and totals=={("L",0):765,("L",1):20,("HL",0):110}
    print('Old traces at sixteen ticks',totals)


def draw():
    r={int(a['t']):a for a in data('pulse.csv')}
    assert all((r[t]['heavy']=='-1')==(t>22) for t in r)
    p=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 870 375" role="img" aria-labelledby="title detail">',
       '<title id="title">轻车用自己原先的涂膜接上了重车的工作</title>',
       '<desc id="detail">第十八拍轻车涂一号边。第二十拍重车涂三号边。二十二拍三号拨车涂五号，重车离开。二十六拍一号拨车涂三号。三十拍五号拨车涂一号。三十四拍三号再次拨车。</desc>',
       '<rect width="870" height="375" rx="12" fill="#fbfaf6"/>',
       '<g font-family="system-ui, sans-serif" fill="#172f36" font-size="17">']
    def label(x,y,text,anchor="middle",size=17,ink="#172f36",weight=400):
        p.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{ink}" font-size="{size}" font-weight="{weight}">{text}</text>')
    def line(x,y,u,v,ink,thick,dash="none"):
        p.append(f'<path d="M{x} {y}L{u} {v}" fill="none" stroke="{ink}" stroke-width="{thick}" stroke-dasharray="{dash}"/>')
    def dot(x,y,ink,solid):
        fill=ink if solid else '#fbfaf6'
        p.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="{ink}" stroke-width="3"/>')
    deep,teal,rust,muted="#172f36","#007667","#9a4d23","#526167"
    label(24,36,"第一次接手，靠的是轻车先前走过的路", "start",22,deep,650)
    for x,title,ink,fill in [(495,"重车补膜",rust,True),(617,"轻车补膜",teal,True),(741,"膜拨轻车",deep,False)]:
        dot(x,29,ink,fill)
        label(x+16,35,title,"start",16)
    line(24,57,846,57,"#d1d9d6",1)
    label(25,96,"拍数","start",16,muted)
    def x(t):
        return 144+33*(t-18)
    ys={1:148,3:228,5:308}
    for index,y in ys.items():
        label(24,y+6,f"{index} 号边","start",18,deep,600)
        line(105,y,845,y,"#ccd5d1",2)
    line(x(23),111,x(23),329,"#9a4d23",1.5,"5,5")
    label(x(23),354,"第 22 拍末，重车永久离开","middle",16,rust,500)
    last={}
    for t in range(18,39):
        a=r[t]
        signal=int(a["signal"])
        heavy,light=int(a["heavycoat"]),int(a["lightcoat"])
        if heavy<0 and light<0 and not signal:
            continue
        label(x(t),96,str(t),"middle",18,deep,500)
        if signal:
            edge=int(a['rod'])
            start,end=ys[edge],ys[light]
            u,c=last[edge]
            line(u+10,start,x(t)-10,start,c,4)
            s=1 if end>start else -1
            line(x(t),start+9*s,x(t),end-15*s,deep,2)
            for side in (-1,1):
                line(x(t),end-14*s,x(t)+side*6,end-23*s,deep,2)
            dot(x(t),start,deep,False)
        for j,c in ((heavy,rust),(light,teal)):
            if j>=0:
                last[j]=(x(t),c)
                dot(x(t),ys[j],c,True)
    label(510,354,"竖箭头表示同一拍先被拨动，再补膜","start",16,muted)
    p.append('</g></svg>')
    return ('\n'.join(p)+'\n').encode()


if __name__=="__main__":
    describe()
    dest=ROOT/'pulse.svg'
    b=draw()
    if sys.argv[1:]==['--write']:
        with dest.open('xb') as out:
            out.write(b)
    assert dest.read_bytes()==b
    print('Verified diagram from pulse.csv')
