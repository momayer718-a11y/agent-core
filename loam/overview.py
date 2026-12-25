"""Static, numeric heat map of the paired spatial correlations in public data."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from . import book,world,report,figures
from .figures import text
from .surface import require

SEEDS={'first-16':tuple(range(8))+tuple(range(16,24)),'all-32':tuple(range(32))}
BASE=Path(__file__).resolve().parent/'figures'


def shade(v):
    source=(238,242,242)
    end=(5,89,83) if v>=0 else (147,55,29)
    amt=min(1,abs(v))
    return '#'+bytes(round(x*(1-amt)+y*amt) for x,y in zip(source,end)).hex()


def caption(r):
    if not r['answer']['picks']:
        return '空'
    if r['same']:
        return '同图'
    if r['complement']:
        return '互补'
    return f"{r['phi']:+.2f}".replace('-0.00','0.00').replace('+0.00','0.00').replace('-','−')


def draw(h,which):
    seeds=SEEDS[which]
    data=report.selected(h,seeds)
    title=f'{len(seeds)} 个开局   /   每一代的选择还像最初那张图吗？'
    starts=[181+270*j for j in range(4)]
    y0=203
    bottom=y0+len(seeds)*53+(len(seeds)//4-1)*13
    height=bottom+112
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="{height}" viewBox="0 0 1280 {height}"',
         ' font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" role="img" aria-labelledby="t d">',
         '<title id="t">'+title+'</title>',
         '<desc id="d">各行显示相同开局下的四路四代。指标为一百格选择与首代开关的相关系数。参照后续数值表可以重算。</desc>',
         f'<rect width="1280" height="{height}" fill="{figures.PAPER}"/>',
         text(35,48,title,32,bold=True),
         text(35,86,'数字是本代与首代在 100 格上选择的相关系数。正值偏向同处，负值偏向另一边。左图是首代实际选区。',20,figures.GRAY),
         text(40,151,'地块',18,figures.GRAY),text(102,151,'首代',18,figures.GRAY)]
    for j,a in enumerate(world.ARMS):
        x=starts[j]
        out+=['<path d="M'+str(x)+' 106h252" stroke="#afc1c4"/>',
              text(x+126,140,a+'   '+book.ARMS[a],22,bold=True,middle=True)]
        for g in range(4):
            out.append(text(x+30+64*g,179,str(g+1),18,figures.GRAY,middle=True))
    for j,s in enumerate(seeds):
        y=y0+53*j+(j//4)*13
        f=data[world.key(s,0,'F')]
        fruit=f['view']['fruit']
        out+=[text(38,y+26,f'{s+1:02d}',21,bold=True),
              text(38,y+43,'满盘' if len(fruit)==100 else '稀疏',13,figures.GRAY),
              f'<rect x="102" y="{y}" width="40" height="40" fill="#e1e9e9"/>']
        path=''.join(f'M{102+(i%10)*4} {y+(i//10)*4}h3.5v3.5h-3.5z' for i in f['answer']['picks'])
        out.append(f'<path d="{path}" fill="{figures.INK}"/>')
        for u,a in enumerate(world.ARMS):
            for g in range(1,5):
                k=world.key(s,g,a)
                r=data[k]
                phi=r['phi']
                x=starts[u]+64*(g-1)
                fg='#ffffff' if abs(phi)>.60 else '#0b1c24'
                out.extend([f'<g id="c{k}"><rect x="{x}" y="{y}" width="60" height="41" rx="3" fill="{shade(phi)}"/>',
                            text(x+30,y+27,caption(r),16,fg,abs(phi)>.90,True),'</g>'])
    out+=[text(35,bottom+35,'每一路从左到右为四位继任者。整图相同与严格互补单独标出。空表示没有开格。',19,figures.GRAY),
          text(35,bottom+73,'正负方向不是得分高低。打散和复原不继承动作，也可能与首代同图。',19,figures.GRAY)]
    for j in range(100):
        out+=[f'<rect x="{958+2.5*j}" y="{bottom+17}" width="2.6" height="18" fill="{shade((j-49.5)/49.5)}"/>']
    for x,txt in zip((960,1083,1208),('−1','0','+1')):
        out.append(text(x,bottom+66,txt,17,figures.GRAY,middle=True))
    out.append('</svg>')
    return '\n'.join(out)+'\n'


def confirm(contents,h,seeds):
    root=ET.fromstring(contents)
    groups=root.findall('{*}g')
    actual={g.attrib['id'][1:] for g in groups}
    require(len(groups)==len(actual)==16*len(seeds),'missing comparison')
    require(actual=={world.key(s,j,a) for s in seeds for j in range(1,5) for a in world.ARMS},
            'mismatched visits')
    for g in groups:
        r=h[g.attrib['id'][1:]]
        require(g.find('{*}text').text==caption(r) and g.find('{*}rect').attrib['fill']==shade(r['phi']),
                'altered value')


if __name__=='__main__':
    arg=sys.argv[1]
    records=book.replay(strict=False)
    page=draw(records,arg)
    confirm(page,records,SEEDS[arg])
    dest=BASE/(arg+'.svg')
    if '--write' in sys.argv:
        dest.write_text(page)
    require(dest.read_text()==page,'stale plate')
    print(arg,'verified')
