"""A static figure rendered from the step table. No hand-entered vehicle positions."""
import sys
from xml.sax.saxutils import escape
from world import ROOT,read


def picture(write=False):
    frames = {(r['mode'],int(r['phase'])):r for r in read('trace.csv')}
    a,b = (frames[k,26] for k in ['on','off'])
    assert a['q_after']==b['q_after'] and a['after1']==b['after1'] and a['after0']!=b['after0']
    ink='#163448'
    gray='#435f70'
    green='#08725f'
    rust='#a34025'
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="628" viewBox="0 0 1100 628" role="img" aria-labelledby="name desc">',
         '<title id="name">第 26 拍末，所有膜余寿相同，一号车走向不同</title>',
         '<desc id="desc">两份都从 11 号出发。接通过的一份，第 29 拍重涂 12 号。另一份在第 33 拍末失去它。</desc>',
         '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
    def rect(x,y,w,h,fill,r=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')
    def text(x,y,value,size=19,color=ink,weight=400,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')
    rect(0,0,1100,628,'#f4f6f3')
    text(36,46,'第 26 拍末，25 格的膜余寿逐格相同',29,ink,600)
    text(36,81,'一号车刚离开 11 号。两边都把它补满，只有这辆车的去向不同。',19,gray)
    for j,(mode,color) in enumerate([('on',green),('off',rust)]):
        x=28+j*532
        rect(x,108,511,495,'#ffffff',15)
        text(x+23,149,['第 20 拍接通','第 20 拍落空'][j],23,color,600)
        r=frames[mode,26]
        vals=list(map(int,r['q_after'].split('.')))
        before,after,second=(int(r[k])//4 for k in ('before0','after0','after1'))
        def xy(k):
            return x+47+46*(k%5),202+46*(k//5)
        for k,val in enumerate(vals):
            xx,yy=xy(k)
            rect(xx-21,yy-21,42,42,('#e8ecee','#cedce0','#b6cdd3','#a0bec6')[0 if not val else 1+(val-1)//3],6)
            if k in (11,12):
                out.append(f'<rect x="{xx-20}" y="{yy-20}" width="40" height="40" rx="6" fill="none" stroke="{ink if k==11 else green}" stroke-width="2.5"/>')
            text(xx,yy+6,k,16,ink if k!=12 else green,600 if k in (11,12) else 400,'middle')
        xx,yy=xy(after)
        x0,y0=xy(before)
        sign=1 if yy>y0 else -1
        out.append(f'<path d="M{x0} {y0+12*sign} L{xx} {yy-7*sign}" stroke="{color}" stroke-width="4"/>')
        out.append(f'<circle cx="{xx}" cy="{yy}" r="16" fill="{color}"/>')
        text(xx,yy+6,after,16,'#ffffff',600,'middle')
        xx,yy=xy(second)
        out.append(f'<path d="M{xx} {yy-19} l19 19 -19 19 -19 -19Z" fill="#53637a"/>')
        text(xx,yy+6,second,15,'#ffffff',500,'middle')
        text(x+278,209,'一号车',17,gray)
        text(x+278,248,str(before)+' → '+str(after),31,color,600)
        text(x+278,285,'二号车在 '+str(second)+' 号',17,gray)
        text(x+278,345,'11 号　连接',17,ink,500)
        text(x+278,380,'12 号　救路',17,green,500)
        text(x+24,438,'12 号的余寿',17,gray)
        for k in range(8):
            v=int(frames[mode,26+k]['b_left'])
            center=x+46+59*k
            rect(center-21,462,42,54,'#f0f2f1',4)
            if v:
                rect(center-21,516-6*v,42,6*v,color,3)
            text(center,506 if v>=4 else 484,v,17,'#ffffff' if v>=4 else ink,500,'middle')
            text(center,539,26+k,15,gray,400,'middle')
        text(x+25,580,['第 29 拍又获补给，随后一直有膜','第 33 拍末干去，以后没再湿过'][j],20,color,600)
    out+=['</g>','</svg>']
    data='\n'.join(out)+'\n'
    if write:
        (ROOT/'view.svg').write_text(data)
    else:
        assert (ROOT/'view.svg').read_text()==data


if __name__=='__main__':
    picture('--write' in sys.argv)
