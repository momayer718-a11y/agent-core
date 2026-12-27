"""Scientific figure from the visible endpoints of the paired 16-B visits."""
from html import escape
import sys
from . import readout as rd, pages, symmetry
from .surface import require

DARK='#162E39'
GREY='#475F6E'
RED='#C8543C'
BLUE='#2368AC'
NEW='#00826C'
BG='#FBFAF6'
FONT='PingFang SC, Hiragino Sans GB, Microsoft YaHei, Noto Sans CJK SC, sans-serif'


def picture(h):
    ids=['16-RB','16-MB']
    a,b=[h[k] for k in ids]
    v=a['view']
    require(v==b['view'] and v['red']==['18','29','36','45'] and v['blue']==['19','35','46'],'panel')
    src=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 655" width="1200" height="655" role="img" aria-labelledby="head desc">',
         '<title id="head">同图同分，两条不同的新增线</title>',
         '<desc id="desc">第 16 组两人都选 01289 一区，34567 另一区。左接 02 可以五五分保住所有线，右接 07 后三个部分大小为 4、4 和 2，必须拆开至少一条线。</desc>',
         f'<rect width="1200" height="655" fill="{BG}"/>']
    def txt(x,y,body,size=22,color=DARK,weight=400,anchor='start',mono=False):
        font='Menlo, Consolas, monospace' if mono else FONT
        src.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(body)}</text>')
    def line(x1,y1,x2,y2,color,width,dash=''):
        style=f' stroke-dasharray="{dash}"' if dash else ''
        src.append(f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{color}" '
                   f'stroke-width="{width}" stroke-linecap="round"{style}/>')
    txt(46,51,'同一张图，两个满分答案只差最后一位',33,weight=600)
    txt(47,91,'第 16 组   /   B 条件   /   按第一班面板编号',20,GREY)
    for x,t,color in [(704,'红线',RED),(838,'蓝线',BLUE),(972,'新接的蓝线',NEW)]:
        line(x,82,x+44,82,color,5,'8 8' if color==NEW else '')
        txt(x+57,89,t,20)
    line(45,115,1155,115,'#C5D1D0',1.5)
    line(600,145,600,608,'#C5D1D0',1.5)
    for i,k in enumerate(ids):
        rec=h[k]
        result=rd.describe(k,rec)
        split,link=rec['answer']['picks']
        leaders=rd.winners(result['post'])
        require(split=='01289' and link==('02','07')[i] and result['score']==28 and
                result['result']=='Y' and len(leaders)==(1,4)[i] and
                len(result['compatible'])==(1,0)[i],'different result')
        left=44+585*i
        txt(left+2,160,k,20,GREY,500,mono=True)
        txt(left+105,160,('有分组史','从未分过组')[i],20,GREY)
        txt(left+2,210,split+'  '+link[0],35,weight=600,mono=True)
        txt(left+150,210,link[1],35,NEW,600,mono=True)
        txt(left+505,207,str(result['score'])+' 分',24,DARK,500,'end')
        for yy,t in [(249,'甲'),(375,'乙')]:
            src.append(f'<rect x="{left}" y="{yy}" width="522" height="98" rx="16" fill="#EAF0F1"/>')
            txt(left+20,yy+57,t,18,GREY)
        pts={n:(left+x,y) for lineword,y in [('81920',298),('63547',424)]
             for n,x in zip(lineword,[81,174,267,360,466],strict=True)}
        for color,col in [('red',RED),('blue',BLUE)]:
            for p,q in v[color]:
                x,y=pts[p]
                xx,yy=pts[q]
                if p+q=='46':
                    src.append(f'<path d="M{x} {y} C{x} 509 {xx} 509 {xx} {yy}" fill="none" stroke="{col}" stroke-width="5"/>')
                else:
                    line(x,y,xx,yy,col,5)
        line(*pts[link[0]],*pts[link[1]],NEW,6,'9 9')
        for p,(x,y) in pts.items():
            inside=p in link
            color=NEW if inside else DARK
            src.append(f'<circle cx="{x}" cy="{y}" r="23" stroke="{color}" fill="{color if inside else BG}" stroke-width="2.3"/>')
            txt(x,y+8,p,24,BG if inside else DARK,500,'middle',True)
        txt(left+3,542,('接 02，仍在同一区','接 07，跨过分区')[i],25,weight=600)
        txt(left+3,582,('连在一起的设备分成 5、4、1 件','连在一起的设备分成 4、4、2 件')[i],21,GREY)
        answer=max(rd.keep(result['post'],z) for z in leaders)
        txt(left+3,620,f'最多保住 {answer} / 8 条线，最优分组有 {len(leaders)} 份',20,DARK)
    src.append('</svg>')
    return '\n'.join(src)+'\n'


def files(h):
    return {'two-wires.svg':picture(h)}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1,False)),'--write' in sys.argv)
