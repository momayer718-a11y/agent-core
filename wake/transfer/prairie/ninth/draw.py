"""Static illustration of the registered example using its actual graph and phases."""
from math import hypot
from audit import read,decode
from topology import parse


def render(data):
    row = read(data('routes.csv'))[3303]
    graph = read(data('graphs.csv'))[int(row['id'])]
    edges = parse(11,graph['shape'])
    p = int(row['P'])
    points = [(72,245),(205,263),(87,145),(267,145),(42,323),(103,368),
              (199,345),(314,233),(175,48),(348,48),(434,145)]
    navy,teal,orange,gray = '#173249','#006e70','#ac4b14','#b2c1c9'
    body = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 710" width="1080" height="710">',
            '<title>第 3303 号装置，3 号点由去程接力改为回程接力</title>',
            '<desc>旧路为 2 到 3 到 A。新路为 2 到 8 到 9 到 A，随后经 3 返回 2。</desc>',
            '<rect width="1080" height="710" rx="18" fill="#f5f7f9"/>',
            '<g font-family="Arial, sans-serif" text-anchor="middle">']
    put = body.append
    def text(x,y,s,size=18,color=navy,weight=400):
        put(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{s}</text>')
    def line(x,y,a,b,c,w,dash='none'):
        put(f'<path d="M{x:.2f} {y:.2f} L{a:.2f} {b:.2f}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash}"/>')
    def arrow(a,b,c):
        x,y = points[a]
        u,v = points[b]
        length = hypot(u-x,v-y)
        i,j = (u-x)/length,(v-y)/length
        x0,y0 = u-i*23,v-j*23
        x1,y1 = x0-i*13,y0-j*13
        line(x,y,x1,y1,c,5,'10 5' if c==orange else 'none')
        put(f'<path fill="{c}" d="M{x0:.2f} {y0:.2f} L{x1-7*j:.2f} {y1+7*i:.2f} L{x1+7*j:.2f} {y1-7*i:.2f} Z"/>')
    text(540,42,'同一份样本绕开了 3 号点，下一次发出仍要靠它',25,navy,700)
    line(164,77,212,77,teal,5)
    text(292,83,'样本去路',18,teal)
    line(394,77,442,77,orange,5,'10 5')
    text(564,83,'维持节拍的其余触发',18,orange)
    line(724,77,772,77,gray,3)
    text(860,83,'其余现有连接')
    for offset,key,title,rest in [
        (18,'old','原稳态  ·  2 拍交付',(3,7,1,0,2)),
        (548,'new','漏一次后  ·  3 拍交付',(10,3,2))]:
        put(f'<rect x="{offset}" y="108" width="514" height="453" rx="16" fill="white"/>')
        text(offset+257,143,title,21,navy,700)
        put(f'<g transform="translate({offset+19} 154)">')
        phi,path = decode(row[key+'_phase']),decode(row[key])
        for a,b in sorted(edges):
            line(*points[a],*points[b],gray,3)
        for seq,color in [(path,teal),(rest,orange)]:
            for a,b in zip(seq,seq[1:]):
                assert ((a,b) in edges or (b,a) in edges) and (phi[b]-phi[a])%p==1
                arrow(a,b,color)
        for j,(x,y) in enumerate(points):
            active = j in (2,10)
            c = teal if active else (orange if j==3 else navy)
            put(f'<circle cx="{x}" cy="{y}" r="19" fill="{c if active else "white"}" stroke="{c}" stroke-width="2.5"/>')
            text(x,y+6,('A' if j==10 else j),18,'white' if active else c,700)
        text(47,150,'发',17,teal)
        text(434,191,'收',17,teal)
        text(442,63,'同拍' if key=='old' else '接通',16,navy if key=='old' else teal)
        text(380,345,'每 5 拍发一份',18,navy,700)
        text(380,374,'3 向 A 传' if key=='old' else 'A 向 3 传',17,orange)
        put('</g>')
    text(108,610,'时刻',17)
    text(108,657,'激发点',17)
    trace = [r for r in read(data('trace.csv')) if r['case']=='3303'
             and r['mode']=='miss' and -1<=int(r['t'])<=4]
    for i,r in enumerate(trace):
        x = 245+140*i
        text(x,610,r['t'],18)
        text(x,657,'、'.join(r['E']),22,teal if i<=3 else orange,700)
    text(540,694,'0 拍时 3 没有激发。2 拍时 A 收到样本。4 拍时 2 准时发出下一份。',17)
    put('</g></svg>')
    return '\n'.join(body)+'\n'


if __name__=='__main__':
    from pathlib import Path
    Path('example.svg').write_text(render(lambda name:Path(name).read_text()))
