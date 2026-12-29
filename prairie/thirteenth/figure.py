"""A static plate recording the first of all six nominal holdout hits."""
import csv
from pathlib import Path


def draw(rows):
    # Recorded displacements, not reconstructed line art.
    look = {(int(r["local"]),int(r["time"])):r for r in rows if r["example"]=="1"}
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="562" viewBox="0 0 940 562" role="img" aria-labelledby="title desc">',
           '<title id="title">九轮装置中，第二只盘的负担怎样影响远处</title>',
           '<desc id="desc">第 31 拍送盘，33 拍两端分开。第 37 拍剩两根拉线。第 40 拍 1 号把盘送给邻轮 6。独立动力对照继续等。</desc>',
           '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
    ink, blue, rust, note = "#12333b","#076753","#ae4926","#4c6369"
    def box(x,y,w,h,col,r=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{col}"/>')
    def label(x,y,v,sz=17,col=ink,wt=400,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{col}" font-weight="{wt}" text-anchor="{anchor}" font-size="{sz}">{v}</text>')
    box(0,0,940,562,"#f4f7f5",14)
    label(29,44,"第 31 拍同样交盘，远处后来怎样？",28,ink,700)
    label(910,43,"九轮　/　图 24592865408",16,note,400,"end")
    label(30,78,"3 号把盘交给 7 号。看远处 1 号留下了哪些候选线。",18)
    moments=(31,33,37,39,40)
    for i,t in enumerate(moments):
        label(290+135*i,128,f"第 {t} 拍",17,ink,600,"middle")
    for part,local in enumerate([0,1]):
        top=145+160*part
        box(18,top,904,148,"#ffffff",10)
        label(34,top+37,"另供动力" if not local else "7 号承担负载",19,ink,700)
        label(34,top+77,"与 4 相差",17,rust)
        label(34,top+111,"与 6 相差",17,blue)
        label(34,top+136,"单位为格",14,note)
        for i,t in enumerate(moments):
            p=look[local,t]
            x=290+135*i
            alert=p["issued"]=="1>6"
            text="交给 6" if alert else " · ".join(p["active_b"].split())
            box(x-61,top+10,122,37,blue if alert else "#e9efed",6)
            label(x,top+35,text,16,"white" if alert else ink,700,"middle")
            for k,y,c in ((4,77,rust),(6,111,blue)):
                value=abs(int(p["x"+str(k)])-int(p["x1"]))/int(p["den"])
                label(x,top+y,format(value,".5f"),17,c,600,"middle")
                box(x-46,top+y+5,92,3,"#e5e9e8")
                box(x-46,top+y+5,round(value*345,3),3,c)
                box(x+18,top+y+2,1.5,9,ink)
    label(30,492,"黑标为 3/16 格。第 37 拍通向 2、4 的线先断，第 40 拍通向 5 的线也断。",17)
    label(30,520,"4 是间接轮，6 是邻轮。细线断后仍可计算两轮的位移差。位置编号只供读图。",17,note)
    label(30,546,"六例中的第一例。六例都未通过预先约定的全程公差检验。",16,note)
    return chr(10).join(out+["</g></svg>",""])


if __name__=="__main__":
    here=Path(__file__).resolve().parent
    with (here/"motion.csv").open() as f:
        print(draw(csv.DictReader(f)),end="")
