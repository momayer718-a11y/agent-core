"""Two excerpts of trajectories already scored in curve and loop."""
from pathlib import Path
import sys
from ring import groups,remove,advance,emit

HERE = Path(__file__).resolve().parent
TRACE = ("ring phase rule time edge from_cell to_cell scanned_life arm hit heavy light "
         "life q0 q1 q2 q3 q4 q5")


def excerpt(index,group,p,steps):
    seed,focus,_,cycle,scene,entries = group
    n,h,f,g,k = scene
    assert (index,seed,p) in ((1,340076,2),(16,340474,0))
    partial = n,h,[(z,-1 if edge==focus else edge) for z,edge in f],g,k
    for rule in (["real","tape"] if index==1 else ["all","target"]):
        board = {"real":scene,"tape":scene,"all":remove(scene),"target":partial}[rule]
        u = cycle[p]
        for j in range(steps):
            x,a,b,q = u
            ref = cycle[(p+j)%len(cycle)]
            read = ref[-1][x] if rule=="tape" else q[x]
            force = read>0 and (index!=1 or j!=0)
            v,hit = advance(board,u,force)
            heavy = board[2][a][1]
            light = board[4 if hit else 3][b][1]
            yield (index,p,rule,j+1,x,b//4,v[2]//4,q[x],int(force),int(hit),
                   heavy,light,v[3][focus],*v[3])
            u = v


def drawing(rows):
    v = {(r[2],r[3]):r for r in rows if r[0]==16}
    assert v["target",117][10]==5
    assert (v["all",120][9],v["target",120][9])==(0,1)
    assert (v["all",135][12],v["target",135][12])==(16,0)
    bg,fg,quiet = "#fcfbf7","#183638","#415d60"
    left,right = "#007368","#a54320"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="614" viewBox="0 0 1060 614" role="img" aria-labelledby="a b">',
           '<title id="a">第 120 拍车在格 2 分道，第 135 拍一条有膜一条断膜</title>',
           '<desc id="b">同样不再让重车涂目标边。撤去全行供给时，轻车按原路每八拍回来。只撤目标边时，别处的膜仍让杆拨走轻车。</desc>',
           f'<rect width="1060" height="614" fill="{bg}"/>',
           '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
    def caption(x,y,text,size=19,color=fg,weight=400,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{text}</text>')
    def line(x,y,x2,y2,c,w=1):
        out.append(f'<path d="M{x} {y} L{x2} {y2}" fill="none" stroke="{c}" stroke-width="{w}"/>')
    def dot(x,y,c,r=5):
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
    caption(40,44,"重车少涂一条边，为什么比全停更糟？",29,fg,600)
    caption(40,80,"340474 号板  /  循环 16  /  相位 0 开始撤供  /  目标边 1—2",18,quiet)
    line(40,100,1020,100,"#c7d3d0")
    for x,title in [(40,"第 117 拍"),(368,"第 120 拍"),(718,"第 135 拍")]:
        caption(x,138,title,21,fg,600)
    for mode,y,color,labels in [
        ("all",177,left,["重车处处停涂","边 5—0 已干，车走 2 → 8","轻车补到，还剩 16 拍"]),
        ("target",223,right,["重车仍涂边 5—0","杆把车拨走，车走 2 → 32","轻车没来，目标边干掉"])]:
        for x,value in zip((40,368,718),labels):
            dot(x+6,y-6,color)
            caption(x+22,y,value,19,color,500)
    line(40,250,1020,250,"#c7d3d0")
    caption(40,289,"目标边的膜还能撑几拍",21,fg,600)
    caption(1016,288,"每拍结束时读数",17,quiet,400,"end")
    def col(t):
        return 112+32*(t-116)
    for y,mode,name,color in [(398,"all","全停",left),(526,"target","仅停目标",right)]:
        caption(20,y-36,name,17,color,600)
        line(96,y,1010,y,"#bdceca")
        for t in range(116,144):
            life = v[mode,t][12]
            x = col(t)
            if life:
                out.append(f'<rect x="{x-12}" y="{y-5*life}" width="24" height="{5*life}" rx="2" fill="{color}"/>')
            else:
                line(x-6,y-7,x+6,y+5,color,3)
                line(x-6,y+5,x+6,y-7,color,3)
            if t in (119,127,135,139,143):
                caption(x,y-5*life-7 if life else y-14,str(life),15,color,500,"middle")
    for j in (117,120,123,127,131,135,139,143):
        caption(col(j),553,str(j),17,fg,400,"middle")
    caption(40,593,"全停时轻车进入八拍一圈的轨道。仅停目标时，第 139 拍又有膜，之后还会反复中断。",18,quiet)
    return ("\n".join(out+["</g></svg>"])+"\n").encode()


def main():
    all_groups = list(groups())
    rows = list(excerpt(1,all_groups[0],2,192))+list(excerpt(16,all_groups[15],0,300))
    emit("trace.csv",TRACE,rows)
    raw = drawing(rows)
    dest = HERE/"chain.svg"
    if sys.argv[1:]==["--write"]:
        with dest.open("xb") as fp:
            fp.write(raw)
    assert raw==dest.read_bytes()
    print("chain.svg",len(raw),"bytes")


if __name__=="__main__":
    main()
