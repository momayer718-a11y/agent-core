"""A static diagram. Numbers come from the checked trajectory table."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
INK = "#182f38"
MUTE = "#49626a"
LINE = "#8ca1a4"
SEA = "#076f68"
OCHRE = "#a04920"
BLUE = "#305784"


def rect(x,y,w,h,fill,rx=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')


def draw(d, stroke=LINE, width=3, fill="none"):
    print(f'<path d="{d}" stroke="{stroke}" stroke-width="{width}" '
          f'stroke-linecap="round" stroke-linejoin="round" fill="{fill}"/>')


def circle(x,y,r,fill,stroke="none",w=1):
    print(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>')


def text(x,y,s,size=21,color=INK,weight=400,anchor="start"):
    print(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
          f'font-size="{size}" font-weight="{weight}">{escape(str(s))}</text>')


def center(x,y,s,size=21,color=INK,weight=400):
    text(x,y,s,size,color,weight,"middle")


def diagram(bits):
    rect(40,141,459,413,"white",18)
    text(66,183,"六面镜子的初始方向",25,INK,650)
    x = (142,253,364)
    y = (312,414)
    draw("M142 312 V257 Q142 240 159 240 H347 Q364 240 364 257 V312",BLUE,4)
    draw("M253 240 V312",BLUE,4)
    draw("M194 233 L204 240 L194 247 M311 233 L301 240 L311 247 M246 267 L253 277 L260 267",BLUE)
    circle(253,240,5,BLUE)
    center(253,224,"北管汇入 1 号",18,BLUE,550)
    for cx in x:
        draw(f"M{cx} 312 V471 m-9 0 h18")
    for cy in y:
        draw(f"M85 {cy} H453 m0 -10 v20")
        rect(422,cy-15,9,30,"#e0a65b",3)
    draw("M85 302 V322")
    draw("M70 414 H110 M99 406 L110 414 L99 422",SEA,4)
    text(64,392,"入口",17,SEA,650)
    center(439,390,"孔 1",17,OCHRE,600)
    center(439,288,"孔 0",17,OCHRE,600)
    for i, bit in enumerate(bits):
        cx,cy = x[i%3], y[i//3]
        c = SEA if i in (3,5) else INK
        circle(cx,cy,25,"#dcf3ed" if i in (3,5) else "#f1f6f7",c,2)
        slope = 14 if bit == "1" else -14
        draw(f"M{cx-14} {cy-slope} L{cx+14} {cy+slope}",c,5)
        center(cx+28,cy+34,i,18,c,700)
    center(269,516,"每碰一次就翻面。回程净改变 3、5 号。",19,SEA,550)


def merge_box(a,b,m,left,right,back):
    rect(517,141,663,413,"white",18)
    text(544,183,"两条去程在哪里合到一起？",25,INK,650)
    for y,s,from_cell,t,color,fill in (
            (212,a,2,m[0],BLUE,"#ebf1fa"),(309,b,0,m[1],SEA,"#e1f3ed")):
        rect(544,y,265,80,fill,12)
        text(562,y+31,s,24,color,700)
        text(562,y+61,f"走 {t} 步，从 {from_cell} 号向北",18,color)
    draw("M809 252 H827 Q843 252 843 269 V283 Q843 300 859 300 H879",BLUE)
    draw("M809 349 H827 Q843 349 843 332 V317 Q843 300 859 300 H879",SEA)
    draw("M870 293 L880 300 L870 307",INK)
    rect(886,235,265,130,"#f3f1eb",13)
    center(1018,270,"从 1 号的北口进",20,MUTE)
    center(1018,308,format(m[-1],"06b"),26,INK,700)
    center(1018,339,"珠子和镜位完全相同",18,MUTE)
    draw("M1018 365 V408 M1011 399 L1018 409 L1025 399",INK)
    rect(544,416,607,112,"#f1f6f5",12)
    text(562,450,f"再碰 1、2、5 号，到达同一东孔",21,INK,600)
    text(562,487,f"到孔时  {a}",21,BLUE,600)
    draw("M745 480 H913 M903 473 L914 480 L903 487",SEA)
    center(828,514,f"原珠折返 {back} 步",17,SEA,600)
    text(933,487,f"出板时  {b}",21,SEA,600)
    assert left-m[0] == right-m[1] == 3


def main():
    with (ROOT/"renewal.jsonl").open() as f:
        sample = json.loads(next(f))
    assert sample["case"] == [3,2,3,1,1,4]
    trips = {}
    for line in (ROOT/"paths.txt").read_text().splitlines():
        if line.startswith("six "):
            state,t,j,n,cut,end,_,total = map(int,line.split()[1:])
            trips[state] = (t,end,j)
    prefix = sample["prefix"]
    a,b = (format(i[0],"06b") for i in (prefix[0],prefix[-1]))
    left,right = trips[prefix[0][0]][0],trips[prefix[-1][0]][0]
    print('<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="938" viewBox="0 0 1220 938">')
    print("<title>六镜板上的去程合流和回程写入</title>")
    print("<desc>初次十四步，以后十步。提前一步取走回珠，下一趟八步，往后每趟二十二步。</desc>")
    rect(0,0,1220,938,"#f4f4ee")
    print('<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">')
    text(44,64,f"同一颗珠子的回程，把下一趟从 {left} 步改成 {right} 步",39,INK,700)
    text(46,107,"每趟都从 3 号西口出发。只数碰镜次数，第一次触到东孔就记下步数，珠子继续走到出板。",21,MUTE)
    diagram(a)
    merge_box(a,b,sample["merge"],left,right,len(prefix)-1)
    rect(40,573,1140,332,"white",18)
    text(66,616,"回程少走最后一步，下一趟反而更快",26,INK,650)
    text(66,651,"只改变第一次到孔后的处理。此后每趟都让珠子自然折返。",19,MUTE)
    for x,label in [(181,"第一次回程"),(460,"出板或取走时"),(697,"下一趟"),(889,"再下一趟"),(1082,"以后每趟")]:
        center(x,691,label,18,MUTE,550)
    for i,(k,label,bg,accent) in enumerate([
            (0,"到孔即取走","#edf2f8",BLUE),(17,"差一步取走","#fbeddf",OCHRE),
            (18,"自然走完","#e2f3ed",SEA)]):
        row = 703+62*i
        rect(64,row,1092,55,bg,10)
        text(85,row+35,f"{k} 步",20,accent,650)
        text(164,row+35,label,20,accent,550)
        state = prefix[k][0]
        center(460,row+36,format(state,"06b"),22,accent,600)
        for x in (697,889,1082):
            t,state,hole = trips[state]
            assert hole == 1
            center(x,row+36,f"{t} 步",23,accent,700)
        for x in (793,985):
            draw(f"M{x-22} {row+28} h44 m-8 -6 l8 6 l-8 6",accent,2)
        assert state == trips[state][1]
    print("</g></svg>")


if __name__ == "__main__":
    main()
