"""A pair of actual three-step sequences and their one-step late controls."""
from html import escape
from xml.etree import ElementTree as ET
from loam.surface import require
from . import pages, world as w


def draw(h):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="806" viewBox="0 0 1120 806" role="img">',
             '<title>01 地块两个起点的第二代、第三代以及第四代原路和晚换终局</title>',
             '<desc>青绿格表示实际选择，橙点表示果子。第四代原路重现第二代，晚换未重现。</desc>',
             '<rect width="1120" height="806" fill="#f7f8f4"/>',
             '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif" fill="#142e37">']
    add = parts.append

    def label(x,y,content,size=17,weight=400,color='#142e37',anchor='start'):
        add(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{weight}" font-size="{size}" '
            f'text-anchor="{anchor}">{escape(content)}</text>')

    label(31,41,'01 号地  /  同一位第三人留下的两种后果',26,650)
    add('<rect x="785" y="24" width="16" height="16" rx="3" fill="#126963"/>')
    label(810,39,'实际开格',16)
    add('<circle cx="932" cy="32" r="6" fill="#e77a1e" stroke="white" stroke-width="1"/>')
    label(946,39,'盘上的果子',16)
    label(32,75,'最后两列共享同一位第三人。晚换只移动没有采到果子的位置，第三人的收获和得分完全相同。',17,400,'#45626b')
    add('<path stroke="#cedbd7" d="M32 97 H1086"/>')
    headings = ('第二代','第三代','第四代 · 原路','第四代 · 晚换')
    xs = (133,378,623,868)
    for j,(x,heading) in enumerate(zip(xs, headings)):
        label(x+100,134,heading,20,600,'#95562a' if j==3 else '#173d46','middle')
    for row,origin in enumerate(('3','4')):
        y = 155 + 303*row
        label(31,y+86,'起点 '+origin,20,600)
        label(31,y+115,'五行' if row==0 else '右半盘',15,500,'#45626b')
        ref = set(w.route(h,1,2,origin+'L')['answer']['picks'])
        for j,(g,lane) in enumerate(((2,'L'),(3,'L'),(4,'L'),(4,'V'))):
            x = xs[j]
            rec = w.route(h,1,g,origin+lane)
            fruit = set(rec['view']['fruit'])
            mask = set(rec['answer']['picks'])
            add(f'<g id="p-{rec["case"]["id"]}">')
            for p in range(100):
                px,py = x+20*(p%10),y+20*(p//10)
                fill = '#126963' if p in mask else '#dfe7e4'
                add(f'<rect x="{px}" y="{py}" width="18.5" height="18.5" rx="2" fill="{fill}"/>')
                if p in fruit:
                    add(f'<circle cx="{px+9.25}" cy="{py+9.25}" r="5.2" fill="#e77a1e" stroke="white" stroke-width="1.2"/>')
            add('</g>')
            label(x+100,y+226,f"开 {len(mask)} 格，采到 {len(mask & fruit)} 颗",16,400,'#45626b','middle')
            gap = len(mask ^ ref)
            desc = ('第二人的选择','100 格全部翻转','与第二代完全一致',f'与第二代相差 {gap} 格')[j]
            require(j==3 or gap==(100 if j==1 else 0), 'annotation drift')
            label(x+100,y+256,desc,18,600,'#95562a' if j==3 else '#125c58','middle')
    add('<path stroke="#cedbd7" d="M32 437 H1086 M32 744 H1086"/>')
    label(32,779,'每格按实际坐标绘制，左上角为 (0, 0)。每张盘均有 18 颗果子。起点 3 和 4 是同一人试过的两个方案。',16,400,'#45626b')
    add('</g></svg>')
    svg = '\n'.join(parts)+'\n'
    doc = ET.fromstring(svg)
    grids = [g for g in doc.iter() if g.get('id','').startswith('p-')]
    require(len(grids)==8, 'missing trace')
    for group in grids:
        rec = h[group.get('id')[2:]]
        rects = [p for p in group if p.tag.endswith('rect')]
        fruit = [p for p in group if p.tag.endswith('circle')]
        require(len(rects)==100 and len(fruit)==18 and
                [n for n,p in enumerate(rects) if p.get('fill')=='#126963']==rec['answer']['picks'] and
                [(float(c.get('cx')),float(c.get('cy'))) for c in fruit]==[
                    (float(rects[n].get('x'))+9.25,float(rects[n].get('y'))+9.25) for n in rec['view']['fruit']],
                'incorrect geometry')
    return svg


if __name__ == '__main__':
    require(draw(pages.replay())==(w.HERE/'late.svg').read_text(), 'figure drift')
