"""Static diagram of the preselected sustained gain; all cell counts from walk.csv."""
from collections import Counter
from csv import DictReader


def render(data):
    path = [r for r in DictReader(data('walk.csv').splitlines()) if r['board']=='2546']
    series = [r for r in DictReader(data('series.csv').splitlines()) if r['board']=='2546']
    navy,muted,teal,amber,cold = '#16354c','#405e71','#00726b','#b64a10','#6c8da8'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="850" viewBox="0 0 1080 850">',
           '<title>同一块初板，为什么一次绕行后能持续赶上读出</title>',
           '<desc>A 首次用 18 拍。此后从 B 进入只访问上半区，每格访问偶数次，24 拍后整板复原。对照首次从 B 进入花 106 拍。</desc>',
           '<g font-family="Arial, sans-serif">']
    add = svg.append
    def rect(x,y,w,h,fill,rad=0):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rad}" fill="{fill}"/>')
    def text(x,y,s,size=18,color=navy,weight=400,align='middle'):
        add(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" fill="{color}" font-weight="{weight}">{s}</text>')
    def line(x,y,u,v,color,w,dash='none'):
        add(f'<path d="M{x} {y} L{u} {v}" stroke="{color}" stroke-width="{w}" stroke-dasharray="{dash}"/>')
    rect(0,0,1080,850,'#f3f6f8',15)
    text(540,42,'2546 号初板  ·  一次绕行后，每份都赶上了读出',26,navy,700)
    text(540,76,'数字为单份载体经过每格的次数。每次经过翻转一次，偶数次后复原。',18,muted)
    panels = [('first','首次从 A 绕行','10 格留下改变',navy),
              ('cold','未经 A，首次从 B 进入','首次超时',amber),
              ('hot','经历 A，随后每次从 B 进入','全部格点都复原',teal)]
    for col,(tag,title,note,accent) in enumerate(panels):
        x = 16+352*col
        rect(x,102,344,326,'#ffffff',14)
        counts = Counter(int(r['cell']) for r in path if r['part']==tag)
        text(x+172,135,title,19,navy,600)
        for cell in range(16):
            y = 153+(cell//4)*49
            xx = x+76+(cell%4)*49
            v = counts[cell]
            fill = '#edf2f5' if v==0 else ('#ffe4d1' if v%2 else '#cceee9')
            rect(xx,y,46,46,fill,5)
            text(xx+23,y+30,v,20,(muted if v==0 else amber if v%2 else teal),600)
        text(x+52,233,'A',19,navy,700)
        text(x+292,233,'B',19,navy,700)
        text(x+172,382,str(sum(counts.values()))+' 拍',26,accent,700)
        text(x+172,410,note,17,muted)
    rect(16,445,1048,390,'#ffffff',14)
    text(46,482,'随后反复在 B 漏接',22,navy,700,'start')
    rect(377,469,16,13,cold,2)
    text(404,481,'未经历组',16,muted,400,'start')
    rect(518,469,16,13,amber,2)
    text(546,481,'未经历组超时',16,muted,400,'start')
    line(705,477,746,477,teal,3)
    text(758,481,'经历组始终 24 拍',16,teal,600,'start')
    before = [r for r in series if r['history']=='cold']
    after = [r for r in series if r['history']=='hot']
    assert len(after)==1 and after[0]['latency']=='24' and after[0]['finish']==after[0]['start']
    def y(t):
        return 750-2*t
    left,step = 82,38
    rect(left+12*step,504,13*step,246,'#f4f7fa')
    text(732,531,'第 13 至 25 次的 13 个等待时间循环出现',17,muted,600)
    for t in (0,32,64,96):
        text(65,y(t)+5,str(t),15,muted,400,'end')
        line(left,y(t),1032,y(t),'#c7d4dd',1)
    text(54,525,'拍',16,muted)
    for i,row in enumerate(before):
        x = left+i*step+19
        v = int(row['latency'])
        rect(x-11,y(v),22,v*2,amber if v>32 else cold,2)
        if v>32:
            text(x,y(v)-8,v,15,amber,600)
        if i in (0,3,7,11,12,15,19,24):
            text(x,774,i+1,16,muted)
    line(left,y(32),1032,y(32),amber,1.5,'5 5')
    line(left,y(24),1032,y(24),teal,3)
    text(540,813,'每份的读出时限为 32 拍。未经历组进入循环后每 13 份有 4 份超时。',17,navy)
    add('</g></svg>')
    return '\n'.join(svg)+'\n'


if __name__=='__main__':
    from pathlib import Path
    Path('example.svg').write_text(render(lambda name:Path(name).read_text()))
