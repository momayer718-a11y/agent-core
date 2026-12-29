"""Static diagram of the first fully resolved pair of routes."""
import csv
from pathlib import Path
from xml.sax.saxutils import escape

INK = "#172d38"
MUTED = "#455e68"
LIVE = "#08766d"
OTHER = "#7993a7"
FAKE = "#bd561f"
GHOST = "#dce5e6"
LIGHT = "#f3f5f3"


def box(x,y,w,h,color,r=8):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')


def dot(x,y,r,color):
    print(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')


def word(x,y,s,size=20,color=INK,weight=400,align="start"):
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
          f'font-weight="{weight}" text-anchor="{align}">{escape(str(s))}</text>')


def center(x,y,s,size=20,color=INK,weight=400):
    word(x,y,s,size,color,weight,"middle")


def rule(x,y,ex,ey,col=GHOST,w=2):
    print(f'<line x1="{x}" y1="{y}" x2="{ex}" y2="{ey}" stroke="{col}" stroke-width="{w}"/>')


def unpack(v):
    return [int(mask,16) for mask in v.split(".")]


def matrix(x,stage,graph,truth):
    count = sum(v.bit_count() for v in graph)
    box(x,488,370,310,"white",14)
    word(x+22,532,stage,24,INK,620)
    word(x+347,532,f"{count} 条",22,LIVE,650,"end")
    for j in range(8):
        center(x+67+37*j,570,j,17,MUTED,550)
    for i,row in enumerate(graph):
        y = 600+37*i
        center(x+29,y+6,i,17,MUTED,550)
        for j in range(8):
            p = x+67+37*j
            on = bool(row & (1<<j))
            if on:
                col = LIVE if truth[i] & (1<<j) else OTHER if sum(truth)&(1<<j) else FAKE
                dot(p,y,11,col)
            else:
                dot(p,y,4,GHOST)
    caption = {32:"每排接入全部 8 列", 8:"每排留下一根真线和一根副板线", 4:"每排只接自己的真线"}
    center(x+185,768,caption[count],19,MUTED)


def main():
    with Path(__file__).with_name("wiring.tsv").open() as f:
        row = next(r for r in csv.DictReader(f,delimiter="\t")
                   if r["mode"]=="both" and r["errors"]=="0,0,0,4")
    truth = unpack(row["truth"])
    own,peer = "0123"+row["main"],"0123"+row["peer"]
    assert (own,peer,row["first"]) == ("01230123","01231032","7")
    assert truth[0]==8 and unpack(row["4"])[0]==9 and unpack(row["5"])[0]==8
    assert unpack(row["7"]) == unpack(row["next"]) == truth
    print('<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="994" viewBox="0 0 1220 994">')
    print("<title>两条同步来路在第五站分开</title>")
    print("<desc>第一段最后每排剩两根，第二段开始排除巧合。本例在第七站只剩四条真线。</desc>")
    box(0,0,1220,994,LIGHT,0)
    print('<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">')
    word(40,62,"一颗滚珠走过八站，哪几条线会留下？",39,INK,700)
    word(42,104,"第一个完全分开的布局。两板的后四站分别走 0123、1032。图中颜色由旁通试验事后标出。",21,MUTED)
    box(38,135,1144,330,"white",14)
    word(62,178,"只看 0 排的两条候选线",25,INK,620)
    word(62,211,"小格填色表示该站晚放行 3 个时间单位。",18,MUTED)
    for j in range(8):
        px = 259+55*j+(18 if j>=4 else 0)
        if j == 4:
            box(px-24,231,49,207,"#f9ebdc",10)
        center(px,257,j+1,18,FAKE if j==4 else MUTED,600)
    word(64,257,"站次",17,MUTED)
    for k,(label,sequence,color) in enumerate([
            ("本排的支管 X",own,INK),("3 列 · 真回管",own,LIVE),
            ("0 列 · 副板回管",peer,FAKE)]):
        y = 292+57*k
        word(63,y+7,label,19,color,600)
        for j,t in enumerate(sequence):
            px = 259+55*j+(18 if j>=4 else 0)
            box(px-16,y-14,32,28,color if t=="0" else "#e4ebec",5)
    rule(720,166,720,431)
    word(747,185,"第 5 站的两种碰撞顺序",23,INK,650)
    for k,(seq,ints,why,col) in enumerate([
            ("X  Y  Y  X","1 → 0 → 0 → 0 → 1","仍接通",LIVE),
            ("Y  X  Y  X","1 → 2 → 2 → 2 → 2","断开",FAKE)]):
        y = 235 + k*95
        word(749,y,seq,23,col,650)
        word(749,y+34,ints,21,INK)
        word(1104,y+34,why,20,col,650,"middle")
    word(747,423,"滑片转到 2，两面的冲击都够不到它了。",18,MUTED)
    for i,(title,k) in enumerate([("扰动前","pre"),("第 4 站后","4"),("第 7 站后","7")]):
        matrix(38+387*i,title,unpack(row[k]),truth)
    for i,(x,label,col) in enumerate([(58,"本排真线",LIVE),(224,"本板别排",OTHER),
                                      (393,"副板",FAKE),(522,"断开",GHOST)]):
        dot(x,835,8 if i<3 else 5,col)
        word(x+18,842,label,19,MUTED,520)
    word(1156,842,"从上到下是 4 排，从左到右是 8 个插孔。",18,MUTED,400,"end")
    box(38,868,1144,97,"#dfefec",12)
    word(62,907,"576 类中有 216 类最终只留下四条真线。",23,LIVE,620)
    word(62,942,"其余 360 类都有副板回管从头到尾跟某一排同步。之后照常运行也不会把它们分开。",20,INK)
    print("</g></svg>")


if __name__ == "__main__":
    main()
