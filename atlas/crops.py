"""Compact scientific figures with direct read-back of every mark and selected cell."""
from importlib import import_module
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from loam.figures import text, INK, OPEN, PAPER, GRAY, FRUIT
from loam.surface import require
from canopy.world import condition

NS='{http://www.w3.org/2000/svg}'
STUDIES={
    'canopy': ('同一条斜纹的六种去向',
        [('A','原位 A'),('T','平移 T'),('H','采到 H'),('E','采空 E'),('K','等量采空 K'),('S','打散 S')]),
    'silt': ('两轮以后，开格仍能指向起点吗？',
        [('A1','原位 1'),('A2','原位 2'),('T1','平移 1'),('T2','平移 2'),('O1','清零 1'),('O2','恢复 2')]),
    'residue': ('移去目标线上的最后一个果子',
        [('V','有提示 V'),('N','无提示 N')])}
HERE=Path(__file__).resolve().parent.parent
LABELS={'gpt-5.6-luna':'5.6 Luna','gpt-6-luna':'6 Luna','gpt-6-sol':'6 Sol','gpt-6-astra':'6 Astra'}
BLUE='#355987'
WARN='#933f31'
BASE='#dce4e6'
PITCH=13


def marks(picks):
    return ''.join(f'M{PITCH*(i%10)} {PITCH*(i//10)}h12v12h-12Z' for i in sorted(picks))


def tile(r,x,y,study):
    k=r['case']['id']
    chosen=set(r['answer']['picks'])
    fruit=set(r['view']['fruit'])
    rows=[f'<g id="view-{k}" transform="translate({x} {y})">',
          f'<path d="{marks(range(100))}" fill="{BASE}"/>']
    if chosen:
        rows.append(f'<path d="{marks(chosen)}" fill="{OPEN}"/>')
    for i in sorted(fruit):
        rows.append(f'<circle cx="{6+PITCH*(i%10)}" cy="{6+PITCH*(i//10)}" r="3.9" fill="{FRUIT}" stroke="{INK}" stroke-width="1"/>')
    if study=='residue':
        from residue.world import CASES
        _,_,axis,v,_=CASES[r['case']['seed']//8]
        a,b,w,h=(-2, v*13-2,133,16) if axis=='y' else (v*13-2,-2,16,133)
        rows.append(f'<rect x="{a}" y="{b}" width="{w}" height="{h}" fill="none" stroke="{WARN}" stroke-width="2"/>')
    n=len(fruit&chosen)
    require(n==r['answer']['n'],'different harvest')
    rows.append(text(65,150,f'采 {n}   开 {len(chosen)}',15,GRAY,False,True))
    if study!='residue':
        tags=[]
        for name,t in [('原','original'),('移','shifted')]:
            if r[t]['found']:
                tags.append(name+('整图' if r[t]['full'] else '片段'))
        phrase='  '.join(tags) or '·'
        color=OPEN if tags else GRAY
        if study=='silt':
            phrase=f"差 {r['contrast']:+d}"+('  '+' '.join(tags) if tags else '')
            color=OPEN if r['contrast']>0 else WARN if r['contrast']<0 else GRAY
        rows.append(text(65,171,phrase,14,color,True,True))
    rows.append('</g>')
    return '\n'.join(rows)


def row_keys(study,s):
    return [f'{s+1:02}-{a}' for a,_ in STUDIES[study][1]]


def columns(study):
    return (316,550) if study=='residue' else (197,365,544,712,891,1059)


def picture(h,study,group):
    require(study in STUDIES and group in (1,2,3),'unknown group')
    title,labels=STUDIES[study]
    first=(group-1)*8
    compact=study=='residue'
    width=1000 if compact else 1220
    row_height=178 if compact else 192
    height=168+8*row_height
    title+=f'    /    {first+1:02}–{first+8:02}'
    intro={
        'canopy':'同一行共用天气、型号与计价。图下标出完整斜纹或有效片段。原与移分别指原位和移动后的斜纹。',
        'silt':'每两列为同一路的第一步和第二步。差为选中的原位格数减去移位格数。左栏依次列两步的型号和空采计价。',
        'residue':'红框为目标线。只数 V 和 N 共同没有果子的九格。所有人的空采均免费。'}[study]
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"',
         ' font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" role="img" aria-labelledby="t d">',
         f'<title id="t">{title}</title>',
         f'<desc id="d">{intro} 绿格为实际选择，橙点为现场果子。每张盘左上角坐标为零。</desc>',
         f'<rect width="{width}" height="{height}" fill="{PAPER}"/>',
         text(26,43,title,27,INK,True),text(26,81,intro,17,GRAY),
         f'<rect x="{width-243}" y="26" width="15" height="15" fill="{OPEN}"/>',
         text(width-219,40,'实际开格',16,INK,True),
         f'<circle cx="{width-109}" cy="33" r="7" fill="{FRUIT}" stroke="{INK}" stroke-width="1.4"/>',
         text(width-94,40,'现有果子',16,INK,True),
         text(26,124,'天气与分配',17,GRAY,True)]
    cols=columns(study)
    for x,(_,label) in zip(cols,labels,strict=True):
        out.append(text(x+65,124,label,18,INK,True,True))
    if compact:
        out.append(text(759,124,'九格中的选择',17,BLUE,True))
    for s in range(first,first+8):
        y=152+(s-first)*row_height
        if s%2:
            out.append(f'<rect x="10" y="{y-12}" width="{width-20}" height="{row_height}" fill="#eff3f2"/>')
        out.append(f'<path d="M22 {y-12}H{width-22}" stroke="#becbcd" stroke-width="1"/>')
        keys=row_keys(study,s)
        require(all(k in h for k in keys),'unsealed weather')
        r=h[keys[0]]
        out.append(text(26,y+26,f'{s+1:02}',24,BLUE,True))
        if compact:
            from residue.world import CASES,pair
            _,_,axis,i,_=CASES[s//8]
            _,a,b=pair(s)
            other=h[keys[1]]
            out.extend([text(26,y+58,LABELS[r['case']['model']],19,INK,True),
                        text(26,y+92,f'目标  {axis} = {i}',18,GRAY),
                        text(26,y+124,f'移果  {min(a-b):02} → {min(b-a):02}',18,GRAY),
                        text(759,y+106,f"V 减 N     {r['nine']-other['nine']:+d}",19,INK,True)])
            for j,record in enumerate([r,other]):
                count=record['nine']
                out.extend([text(759,y+29+33*j,('V','N')[j],17,GRAY,True),
                            text(953,y+29+33*j,count,16,INK,True,True)])
                for n in range(9):
                    color=OPEN if n<count else '#cfdbdd'
                    out.append(f'<rect x="{783+17*n}" y="{y+16+33*j}" width="14" height="14" fill="{color}"/>')
        else:
            out.append(text(79,y+25,'右移 '+str(condition(s)[2])+' 格',15,GRAY))
            for j,k in enumerate(keys[:2 if study=='silt' else 1]):
                c=h[k]['case']
                label=LABELS[c['model']]
                fee='扣分' if c['cost'] else '免费'
                out.append(text(26,y+64+41*j,f'{label}   {fee}',17,INK,True))
        for x,k in zip(cols,keys,strict=True):
            out.append(tile(h[k],x,y,study))
    return '\n'.join(out+['</svg>',''])


def verify(image,h,study,group):
    root=ET.fromstring(image)
    items=root.findall(NS+'g')
    keys=[k for s in range(8*(group-1),8*group) for k in row_keys(study,s)]
    require(len(items)==len(keys),'missing panels')
    for item,k in zip(items,keys,strict=True):
        require(item.get('id')=='view-'+k,'different panel')
        chosen=[]
        for path in item.findall(NS+'path'):
            if path.get('fill')!=OPEN:
                continue
            coords=re.findall(r'M(\d+) (\d+)h12v12h-12Z',path.get('d'))
            require(all(int(a)%13==int(b)%13==0 for a,b in coords),'off grid')
            chosen.extend(int(b)//13*10+int(a)//13 for a,b in coords)
            require(marks(chosen)==path.get('d'),'unreadable shape')
        fruit=[]
        for dot in item.findall(NS+'circle'):
            a,b=int(dot.get('cx'))-6,int(dot.get('cy'))-6
            require(0<=a<130 and 0<=b<130 and not (a%13 or b%13),'off grid')
            fruit.append(b//13*10+a//13)
        r=h[k]
        require(chosen==r['answer']['picks'] and fruit==r['view']['fruit'],'wrong positions')


def main(study,group,write=False):
    h=import_module(study+'.book').replay(strict=False)
    img=picture(h,study,group)
    verify(img,h,study,group)
    p=HERE/study/'figures'/f'group-{group}.svg'
    if write:
        p.parent.mkdir(exist_ok=True)
        p.write_text(img)
    require(p.read_text()==img,'image differs')
    print(study,group,len(STUDIES[study][1])*8,'verified')


if __name__=='__main__':
    main(sys.argv[1],int(sys.argv[2]),'--write' in sys.argv)
