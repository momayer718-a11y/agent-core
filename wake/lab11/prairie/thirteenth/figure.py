"""Draw the first exact reversal from the recorded pulse trains."""
from pathlib import Path
from html import escape
import json

NAVY = "#152f42"
MUTED = "#466070"
GREEN = "#006e63"
RUST = "#a34526"
LINE = "#cad5d4"
WHITE = "#ffffff"
PAPER = "#f7f8f5"


def box(x,y,w,h,color,corner=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{corner}" fill="{color}"/>')


def dot(x,y,r,fill,stroke,width=2):
    print(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')


def label(x,y,msg,size=21,fill=NAVY,bold=400,anchor="start"):
    value = escape(str(msg))
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" fill="{fill}" text-anchor="{anchor}">{value}</text>')


def wire(x,sy,ey,color):
    path = f'M {x} {sy} C {x+90} {sy} {x+108} {ey} {x+198} {ey}'
    for width,paint in ((12,WHITE),(5,color)):
        print(f'<path d="{path}" fill="none" stroke="{paint}" stroke-width="{width}"/>')
    print(f'<path d="M {x+196} {ey-8} l 15 8 l -15 8 Z" fill="{color}"/>')


def layout(x,lo,v,swap):
    box(x,155,523,215,WHITE,14)
    label(x+24,195,"第二处" if swap else "第一处",23,NAVY,700)
    label(x+152,195,f"发运口 {lo} → 收货口 {v}",22,MUTED)
    box(x+24,213,474,1,LINE)
    for i,(name,color) in enumerate((("真路 A",GREEN),("副本 B",RUST))):
        y = 256+65*i
        d = 256+65*(1-i if swap else i)
        label(x+25,y+8,name,23,color,700)
        wire(x+135,y,d,color)
        dot(x+370,d,10,WHITE,color,4)
        label(x+404,y+8,("左口","右口")[i],22,NAVY,600)


def main():
    record = json.loads(Path("twins.jsonl").read_text().splitlines()[-1])["first"]
    m,ell,j,tau,lo,hi,drops,other = record["match"]
    n = record["n"]
    rows = record["periods"]
    assert (n,record["w"],m,ell,j,tau,lo,hi)==(10,1,341,1,3,1,5,7)
    assert drops[0]==-1 and other[0]==3 and rows[0]==rows[1]
    assert rows[2][1][3:5]=="01" and rows[1][1][3:5]=="10"
    assert all(len(set(r[2:]))==1 for r in rows)
    amount = rows[1][2].count("1")
    print('<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="838" viewBox="0 0 1160 838">')
    print('<title>同一份到货记录，两个相反的答案</title>')
    print('<desc>两处都是右口在第三拍缺货，第四拍补上。若只留左口，第一处只剩真路，第二处只剩副本。两股到货以后每圈完全重合。</desc>')
    box(0,0,1160,838,PAPER)
    print('<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">')
    label(44,60,"同一份到货记录，两个相反的答案",38,NAVY,700)
    label(1115,56,"10 格环  /  偶数格各一车",19,MUTED,500,"end")
    label(45,109,"一件货在第 0 拍占 A 的 0 号口，第 1 拍占 B 的 3 号口。两处只有口对位置和接法不同。",22)
    layout(44,lo-ell,lo,False)
    layout(593,hi-ell,hi,True)
    label(45,425,"两处接货位看到的三股来流完全相同",26,NAVY,700)
    dot(929,416,8,NAVY,NAVY)
    label(950,423,"到达",19,MUTED)
    dot(1035,416,8,PAPER,MUTED)
    label(1057,423,"空拍",19,MUTED)
    box(44,453,1072,229,WHITE,14)
    X = lambda t: 204+66*(t+2)
    box(X(3)-29,464,124,205,"#fce9ca",10)
    label(70,497,"拍数",18,MUTED)
    for t in range(-2,12):
        label(X(t),497,str(t).replace("-","−"),19,RUST if t in (3,4) else MUTED,600,"middle")
    for i,(name,data) in enumerate(zip(("托架","左口到货","右口到货"),rows)):
        y = 540+i*53
        label(70,y+7,name,20,NAVY,600)
        for t in range(-2,12):
            present = data[1+t//n][t%n]=="1"
            dot(X(t),y,11,NAVY if present else "none",NAVY if present else "#839aa6")
    label(45,737,"第 3 拍只有右口缺货，第 4 拍补上。左口始终跟得上托架。",24,NAVY,700)
    label(45,784,f"若完全不能等，两处都会只留左口。稳定后每圈卸下 {amount} 件，第一处全是真货，第二处全是副本。",21,MUTED)
    print('</g></svg>')


if __name__=="__main__":
    main()
