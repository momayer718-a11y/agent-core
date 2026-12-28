"""Draw the two open four-slot repairs as actual connected components."""


def figure():
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 466" width="920" height="466">',
           '<title>同样三次接触，顺序不同，传递能力不同</title>',
           '<rect width="920" height="466" rx="18" fill="#f4f6f8"/>',
           '<g font-family="system-ui,sans-serif" text-anchor="middle" fill="#132c41">']

    def text(x, y, s, size=16, fill='#132c41', bold=500):
        out.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{bold}">{s}</text>')

    def panel(x0, order, title):
        out.append(f'<rect x="{x0+12}" y="12" rx="12" width="436" height="442" fill="white"/>')
        text(x0+230, 47, title, 20, bold=700)
        edges = []
        y0 = 96
        for t, pos in enumerate(order):
            text(x0+58, y0+90*t+50, f'{pos}–{pos+1}', 16, '#526576')
            for j in range(4):
                if j not in (pos, pos+1):
                    edges.append(((t,j),(t+1,j),0))
            edges.extend([((t,pos),(t,pos+1),1),((t+1,pos),(t+1,pos+1),-1)])
        colors = {}
        for j, color in [(2, '#087b70'), (3, '#c55311')]:
            touched = {(0,j)}
            for _ in range(len(edges)):
                for u,v,_ in edges:
                    if u in touched or v in touched:
                        touched.update((u,v))
            if any(t==3 for t,_ in touched):
                colors.update((u,color) for u in touched)
        assert len([u for u in colors if u[0]==3]) == (2 if order==(0,1,2) else 0)

        def point(u):
            return x0+122+90*u[1], y0+90*u[0]

        for u,v,direction in edges:
            x,y = point(u)
            a,b = point(v)
            line = (f'C {x} {y+direction*44} {a} {y+direction*44} {a} {b}'
                    if direction else f'L {a} {b}')
            color = colors.get(u,'#9caebc')
            out.append(f'<path d="M {x} {y} {line}" stroke="{color}" stroke-width="5" fill="none"/>')
        for t in range(4):
            for j in range(4):
                x,y = point((t,j))
                color = colors.get((t,j),'#728da0')
                out.append(f'<circle cx="{x}" cy="{y}" r="5" fill="white" stroke="{color}" stroke-width="3"/>')
                if t in (0,3):
                    text(x, y+(-13 if t==0 else 28), j, 16, color, 700)
        text(x0+58, 83, '入口', 15, '#526576')
        text(x0+58, 394, '出口', 15, '#526576')
        detail = '2 → 0　　 3 → 1' if colors else '入口两两接回，出口也两两接回'
        text(x0+230, 431, detail, 17, bold=600)

    panel(0, (0,1,2), '顺着走，留下两条通路')
    panel(460, (0,2,1), '换后两拍，没有通路留下')
    out.append('</g></svg>')
    return '\n'.join(out)+'\n'


if __name__ == '__main__':
    print(figure(), end='')
